"""How intense today may be for somebody without a plan: a level, how long, and at which heart rate."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from enum import StrEnum
from statistics import median

from .injury import FREE, NO_LIMITS, Allowed, SportToday, short_minutes
from .model import RUN_LIKE, Kind, Limit, Modality, Readiness, Session, Zones
from .rules import Rules
from .targets import Thresholds, Zone, target
from .today import suggest

_NO_ENDURANCE = frozenset({Modality.STRENGTH, Modality.OTHER})
# Fewer sessions of one sport say nothing about how long it usually is
_ENOUGH = 3


class Level(StrEnum):
    REST = "rest"
    EASY = "easy"
    STEADY = "steady"
    HARD = "hard"


@dataclass(frozen=True)
class Trained:
    """One session of the past, planned or not."""

    day: date
    modality: Modality
    minutes: int
    hard: bool = False


@dataclass(frozen=True)
class Advice:
    """minutes: from, to. pulse_from and pulse_to: None where there is no such limit or nothing is known.

    modality: the sport the duration and the heart rate are for. sports: what an injury leaves possible;
    empty if nothing is limited. effort: from, to on the scale up to 10.
    """

    level: Level
    minutes: tuple[int, int] | None = None
    modality: Modality | None = None
    pulse_from: int | None = None
    pulse_to: int | None = None
    effort: tuple[int, int] | None = None
    sports: tuple[Modality, ...] = ()
    notes: tuple[str, ...] = ()
    why: tuple[str, ...] = ()


def days_in_row(trained: Sequence[Trained], day: date) -> int:
    """On how many days in a row up to yesterday something was trained."""
    days, count = {t.day for t in trained}, 0
    while day - timedelta(days=count + 1) in days:
        count += 1
    return count


def advise(
    day: date,
    readiness: Readiness,
    trained: Sequence[Trained],
    means: Sequence[Modality],
    thresholds: Thresholds,
    rules: Rules,
    sports: Mapping[Modality, SportToday] = NO_LIMITS,
) -> Advice:
    """The level for today.

    trained: what was done before today, newest or oldest first. means: the sports the athlete does, in
    the order of preference. sports: the limits of an injury, and what a vacation leaves.
    """
    book = rules["advice"]
    past = [t for t in trained if day - timedelta(days=book["history_days"]) <= t.day < day]
    endurance = [t for t in past if t.modality not in _NO_ENDURANCE]
    level, notes, why = _level(day, readiness, past, endurance, rules)
    if level is Level.REST:
        return Advice(level, notes=notes, why=why)

    # Without a limit first, then what was done most, then the order of preference
    often = {m: sum(t.modality is m for t in endurance) for m in means}
    left = [m for m in dict.fromkeys(means) if m not in _NO_ENDURANCE]
    left = [m for m in left if sports.get(m, FREE).possible]
    left.sort(key=lambda m: (sports.get(m, FREE).level is not Allowed.FREE, -often[m]))
    limited = any(today.level is not Allowed.FREE for m, today in sports.items() if m in means)
    if limited:
        why = (*why, rules["injury"]["rule"])
    away = any(today.away for m, today in sports.items() if m in means)
    if not left:
        # Nothing but strength was ever there, or the vacation or the injury leaves nothing
        if any(sports.get(m, FREE).away and sports[m].level is not Allowed.NO for m in means):
            return Advice(Level.REST, notes=(*notes, "away_pause"), why=why)
        if limited:
            return Advice(Level.REST, notes=(*notes, "no_sport_possible"), why=why)
        return Advice(level, notes=notes, why=why)
    modality = left[0]
    sport = sports.get(modality, FREE)
    if sport.level is Allowed.EASY and level is not Level.EASY:
        level, notes = Level.EASY, (*notes, "sport_returning" if sport.returning else "sport_easy")
    if level is not Level.EASY:
        left = [m for m in left if sports.get(m, FREE).level is Allowed.FREE]
    pulse_from, pulse_to, effort = _aims(level, modality, thresholds, rules, day)
    return Advice(
        level=level,
        minutes=_minutes(level, modality, endurance, readiness, sport, rules),
        modality=modality,
        pulse_from=pulse_from,
        pulse_to=pulse_to,
        effort=effort,
        sports=tuple(left) if limited or away else (),
        notes=notes,
        why=tuple(dict.fromkeys((*why, book["minutes_rule"]))),
    )


def _level(
    day: date, readiness: Readiness, past: Sequence[Trained], endurance: Sequence[Trained], rules: Rules
) -> tuple[Level, tuple[str, ...], tuple[str, ...]]:
    book = rules["advice"]
    # What would hold for a hard session decides whether one is possible at all
    asked = Session(day, Modality.RUN, Kind.THRESHOLD, 60, Zones(low=40, mid=20))
    # (yesterday counts further down, with the other days)
    form = suggest(asked, replace(readiness, hard_yesterday=False), rules)
    # That nothing can be compared yet is no reason for anything here
    notes = tuple(note for note in form.notes if note != "hrv_no_baseline")
    why = tuple(dict.fromkeys((book["rule"], *form.why)))
    if form.action == "rest":
        return Level.REST, notes, why
    if days_in_row(past, day) >= book["days_in_row"]:
        return Level.REST, (*notes, "days_in_row"), why
    if form.action == "easier":
        return Level.EASY, notes, why
    if len(endurance) < book["min_sessions"]:
        return Level.EASY, (*notes, "little_history"), why

    week = [t for t in endurance if t.day >= day - timedelta(days=7)]
    hard = sorted({t.day for t in past if t.hard})
    since = (day - hard[-1]).days if hard else None
    limits = rules["hard_days"]
    low = sum(t.minutes for t in week) < limits["low_volume_below_hours"] * 60
    most = limits["max_low_volume" if low else "max_default"]
    if sum(on >= day - timedelta(days=6) for on in hard) >= most:
        return Level.EASY, (*notes, "hard_enough"), why
    if since == 1:
        return Level.EASY, (*notes, "hard_just_now"), why
    if since is not None and since < book["hard_after_days"]:
        return Level.STEADY, (*notes, "hard_just_now"), why
    good = readiness.feeling is not None and readiness.feeling >= rules["today"]["feeling_good"]
    measured = readiness.hrv_week_mean is not None and readiness.hrv_range is not None
    if good or (measured and not readiness.hrv_doubtful):
        return Level.HARD, notes, why
    # Hard is only for a day of which something is known
    return Level.STEADY, (*notes, "form_unknown"), why


def _minutes(
    level: Level,
    modality: Modality,
    endurance: Sequence[Trained],
    readiness: Readiness,
    sport: SportToday,
    rules: Rules,
) -> tuple[int, int]:
    book, step = rules["advice"], rules["advice"]["round_to"]
    own = [t.minutes for t in endurance if t.modality is modality]
    usual = median(own if len(own) >= _ENOUGH else [t.minutes for t in endurance]) if endurance else None
    if usual is None or len(endurance) < book["min_sessions"]:
        low, high = book["few_minutes"]
    else:
        low, high = (usual * share for share in book["easy" if level is Level.EASY else "harder"])
    if modality in RUN_LIKE:
        runs = [t.minutes for t in endurance if t.modality in RUN_LIKE]
        run = rules["run"]
        high = min(high, max(runs) * run["spike_factor"] if runs else run["unknown_history_cap_min"])
    if sport.short:
        high = min(high, short_minutes(modality, usual, rules))
    if readiness.limit is Limit.EASY and readiness.ill:
        high = min(high, rules["illness"]["most_minutes"])
    high = max(step * int(high / step), book["least_minutes"])
    return min(max(step * round(low / step), book["least_minutes"]), high), high


def _aims(
    level: Level, modality: Modality, thresholds: Thresholds, rules: Rules, day: date
) -> tuple[int | None, int | None, tuple[int, int]]:
    """Heart rate from and to, and the effort. "steady" ends where "hard" begins."""
    zone = {Level.EASY: Zone.LOW, Level.STEADY: Zone.MID, Level.HARD: Zone.HIGH}[level]
    effort = tuple(rules["targets"]["effort"][zone.value])
    if level is Level.EASY:
        found = target(modality, Zone.LOW, thresholds, rules, day, indoor=False).heart_rate
        return None, round(found.high) if found else None, effort
    found = target(modality, Zone.MID, thresholds, rules, day, indoor=False).heart_rate
    if found is None:
        return None, None, effort
    border = round(found.low + rules["advice"]["steady_share"] * (found.high - found.low))
    return (round(found.low), border, effort) if level is Level.STEADY else (border, None, effort)
