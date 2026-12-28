"""What to do with today's session, given how the athlete is. A suggestion; the plan stays as it is."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from statistics import fmean, pstdev

from .injury import FREE, NO_LIMITS, Allowed, SportToday, instead, soften
from .model import HARD_KINDS, Kind, Limit, Modality, Profile, Readiness, Session, Suggestion, WeekPlan, Zones
from .rules import Rules


def hrv_range(nights: Sequence[float], rules: Rules) -> tuple[float, float] | None:
    """The athlete's own normal range from the nightly values of the last weeks; None while there are too few."""
    today = rules["today"]
    if len(nights) < today["hrv_baseline_days"] // 2:
        return None
    mean, spread = fmean(nights), pstdev(nights)
    return mean - today["hrv_band_sd"] * spread, mean + today["hrv_band_sd"] * spread


@dataclass(frozen=True)
class Around:
    """What a suggestion needs to know besides the readiness, if an injury is there.

    sports: the limits of today. usual: the athlete's usual minutes in a sport. longest_run: of the last
    30 days, in minutes.
    """

    sports: Mapping[Modality, SportToday] = NO_LIMITS
    profile: Profile | None = None
    usual: Mapping[Modality, float] | None = None
    longest_run: int | None = None


NOTHING = Around()


def suggest_today(
    plan: WeekPlan, day: date, readiness: Readiness, rules: Rules, around: Around = NOTHING
) -> Suggestion:
    """The suggestion for the session of the day that matters most: the hard one, if there is one."""
    sessions = [s for s in plan.sessions if s.day == day and s.kind is not Kind.STRENGTH]
    if not sessions:
        return Suggestion(action="none")
    return suggest(next((s for s in sessions if s.hard), sessions[0]), readiness, rules, around)


def suggest(session: Session, readiness: Readiness, rules: Rules, around: Around = NOTHING) -> Suggestion:
    """Keep the session, do it easier or in another sport, or rest.

    An illness goes before everything, then comes the athlete's own impression. A low HRV, or a bad
    night with a raised resting heart rate, changes nothing if they feel good; it turns a hard session
    into an easy one only if the impression is middling or missing. An injury only counts for its sports,
    and a vacation for those that cannot be done there; a race during it was planned with it.
    """
    rule, ill = rules["today"]["rule"], rules["illness"]
    feeling, limit = readiness.feeling, readiness.limit
    race, strength = session.kind is Kind.RACE, session.kind is Kind.STRENGTH
    sport = around.sports.get(session.modality, FREE)
    illness_rule = ill["rule"] if readiness.ill else ill["return_rule"]
    injury_rule = rules["injury"]["return_rule" if sport.returning else "rule"]

    if race and (limit is not None or sport.level is not Allowed.FREE):
        # A race stays where it is, and whether to start is the athlete's call; but they are told
        notes, why = [], []
        if limit is not None:
            notes.append("race_ill_severe" if limit is Limit.REST else "race_ill")
            why.append(illness_rule)
        if sport.level is not Allowed.FREE:
            notes.append("race_injured")
            why.append(injury_rule)
        return Suggestion("keep", session, None, tuple(why), tuple(notes))
    if limit is Limit.REST:
        return Suggestion("rest", session, None, (illness_rule,), ("ill_severe",))
    if feeling is not None and feeling <= 1:
        return Suggestion("rest", session, None, (rule,), ("feeling_very_low",))
    if race:
        # Nobody runs a race a little easier on advice: it is the athlete's call
        return Suggestion("keep", session, None, (), _baseline(readiness))

    if not sport.possible:
        # On a vacation no rule is needed: the sport cannot be done there
        why, note = ((), "away") if sport.level is not Allowed.NO else ((injury_rule,), "sport_blocked")
        other = None
        if around.profile is not None:
            other = instead(session, around.profile, around.sports, rules, around.longest_run)
        if other is not None and limit is Limit.EASY and readiness.ill:
            other = soften(other, FREE, rules, most=ill["most_minutes"])
        return Suggestion("replace" if other else "rest", session, other, why, (note,))
    if limit is Limit.EASY:
        note = "ill_mild" if readiness.ill else "after_illness"
        if strength:
            return Suggestion("rest", session, None, (illness_rule,), (note, "strength_waits"))
        easier = soften(session, sport, rules, _usual(session, around), ill["most_minutes"] if readiness.ill else None)
        return _softer(session, easier, illness_rule, note)
    if sport.level is Allowed.EASY:
        note = "sport_returning" if sport.returning else "sport_easy"
        if strength:
            return Suggestion("keep", session, None, (injury_rule,), (note,))
        easier = soften(session, sport, rules, _usual(session, around))
        # Only easy means not hard; how long is another thing, until the way back begins
        if easier is not session and (session.hard or sport.returning):
            return _softer(session, easier, injury_rule, note)
        return Suggestion("keep", session, None, (injury_rule,), (note,))
    if strength:
        return Suggestion("keep", session)
    if not session.hard:
        notes = list(_baseline(readiness))
        if feeling is not None and feeling <= rules["today"]["feeling_low"]:
            notes.append("feeling_low_easy_day")
        return Suggestion("keep", session, None, (rule,) if notes else (), tuple(notes))
    return _hard(session, readiness, rules)


def _hard(session: Session, readiness: Readiness, rules: Rules) -> Suggestion:
    today, feeling = rules["today"], readiness.feeling
    notes, why = list(_baseline(readiness)), [today["rule"]]
    if feeling is not None and feeling <= today["feeling_low"]:
        return Suggestion("easier", session, _easy(session, rules), tuple(why), (*notes, "feeling_low"))
    hrv_low = (
        readiness.hrv_week_mean is not None
        and readiness.hrv_range is not None
        and readiness.hrv_week_mean < readiness.hrv_range[0]
    )
    found = []
    if hrv_low and readiness.hrv_doubtful:
        notes.append("hrv_low_cycle")
        why.append(rules["cycle"]["rule"])
    elif hrv_low:
        found.append("hrv_low")
    if readiness.night_poor:
        found.append("night_poor")
        why.append(rules["night"]["rule"])
    if readiness.hard_yesterday:
        found.append("hard_yesterday")
        why.append(rules["exertion"]["rule"])
    good = feeling is not None and feeling >= today["feeling_good"]
    end = "feeling_good" if good else "feeling_missing" if feeling is None else "feeling_middling"
    notes += [f"{code}_{end}" for code in found]
    if found and not good:
        return Suggestion("easier", session, _easy(session, rules), tuple(why), tuple(notes))
    return Suggestion("keep", session, None, tuple(why) if notes else (), tuple(notes))


def _baseline(readiness: Readiness) -> tuple[str, ...]:
    return ("hrv_no_baseline",) if readiness.hrv_range is None else ()


def _usual(session: Session, around: Around) -> float | None:
    return (around.usual or {}).get(session.modality)


def _softer(session: Session, easier: Session, rule: str, note: str) -> Suggestion:
    if easier is session:
        return Suggestion("keep", session, None, (rule,), (note,))
    return Suggestion("easier", session, _because(easier, rule), (rule,), (note,))


def _because(session: Session, rule: str) -> Session:
    return replace(session, why=(rule, "tid_mostly_low"))


def _easy(session: Session, rules: Rules) -> Session:
    """The same sport, easy, and no longer than an ordinary easy session."""
    minutes = min(session.minutes, rules.modality(session.modality)["typical"])
    easy = replace(session, kind=Kind.EASY, minutes=minutes, zones=Zones(low=minutes), reps=0, rep_minutes=0, tags=())
    return _because(easy, rules["today"]["rule"])


def swap_day(session: Session, sessions: Sequence[Session], fixed: frozenset[date], today: date) -> Session | None:
    """With which easy session of a later day of the same week today's hard one can change places.

    sessions: everything planned from the week before to the week after. fixed: days with something
    that cannot be moved any more. None if no day is left that keeps hard days apart.
    """
    sunday = session.day + timedelta(days=6 - session.day.weekday())
    others = {s.day for s in sessions if s.kind in HARD_KINDS and s is not session}
    for offset in range(1, (sunday - session.day).days + 1):
        day = session.day + timedelta(days=offset)
        there = [s for s in sessions if s.day == day and s.kind is not Kind.STRENGTH]
        if day <= today or day in fixed or not there or any(s.kind is not Kind.EASY or s.tags for s in there):
            continue
        if {day - timedelta(days=1), day + timedelta(days=1)} & others:
            continue
        return max(there, key=lambda s: s.minutes)
    return None
