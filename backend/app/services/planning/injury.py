"""What an injury leaves possible, sport by sport, and the way back in stages.

The athlete says for each sport whether it is out of the question or only easy; nothing is concluded
from the part of the body. How ready they are does not change by it.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import date, timedelta
from enum import StrEnum
from types import MappingProxyType

from .model import RUN_LIKE, Kind, Modality, Profile, Session, Zones
from .rules import Rules


class Allowed(StrEnum):
    NO = "no"
    EASY = "easy"
    FREE = "free"


_NO_ENDURANCE = frozenset({Modality.STRENGTH, Modality.OTHER})
_ORDER = {Allowed.NO: 0, Allowed.EASY: 1, Allowed.FREE: 2}


@dataclass(frozen=True)
class SportLimit:
    """One sport of one injury. since: the first day; free_on: the first day it was normal again, None until then.

    clear_pain: the days on which training this sport hurt clearly.
    """

    modality: Modality
    level: Allowed
    since: date
    free_on: date | None = None
    clear_pain: tuple[date, ...] = ()


@dataclass(frozen=True)
class SportToday:
    """What holds for a sport on a day.

    returning: the injury is over and this is the way back, up to and with until.
    short: the first stage of it, with a share of the usual duration.
    away: a vacation on which this sport cannot be done (vacation.py); the level stays the injury's.
    """

    level: Allowed = Allowed.FREE
    returning: bool = False
    short: bool = False
    until: date | None = None
    away: bool = False

    @property
    def possible(self) -> bool:
        return self.level is not Allowed.NO and not self.away


FREE = SportToday()
NO_LIMITS: Mapping[Modality, SportToday] = MappingProxyType({})


def _one(limit: SportLimit, day: date, rules: Rules) -> SportToday:
    book = rules["injury"]
    if day < limit.since:
        return FREE
    if limit.free_on is None or day < limit.free_on:
        return SportToday(limit.level)
    # Pain that was clear starts the way back once more
    pain = [on + timedelta(days=1) for on in limit.clear_pain if limit.free_on <= on < day]
    begin = max([limit.free_on, *pain])
    long = (limit.free_on - limit.since).days >= book["short_break_days"]
    until = begin + timedelta(days=(book["return_days"] if long else book["easy_days"]) - 1)
    if day > until:
        return FREE
    return SportToday(Allowed.EASY, True, long and (day - begin).days < book["short_days"], until)


def sports_today(limits: Iterable[SportLimit], day: date, rules: Rules) -> dict[Modality, SportToday]:
    """The sports with a limit on that day; with several injuries the strictest counts."""
    out: dict[Modality, SportToday] = {}
    for limit in limits:
        found = _one(limit, day, rules)
        if found.level is Allowed.FREE:
            continue
        before = out.get(limit.modality, FREE)
        if (_ORDER[found.level], not found.short) < (_ORDER[before.level], not before.short):
            out[limit.modality] = found
    return out


def short_minutes(modality: Modality, usual: float | None, rules: Rules) -> int:
    """How long the first stage of the way back lets a session be; without a usual duration from the rule book's."""
    if usual is None:
        usual = rules.modality(modality)["typical"]
    step = rules["advice"]["round_to"]
    return max(step * round(usual * rules["injury"]["share"] / step), step)


def soften(
    session: Session, today: SportToday, rules: Rules, usual: float | None = None, most: int | None = None
) -> Session:
    """The session as easy, and as short, as the limits of its sport ask for; the same one if it already is.

    usual: the athlete's usual duration in this sport. most: another limit in minutes.
    """
    if session.kind in (Kind.RACE, Kind.STRENGTH):
        return session
    minutes = session.minutes
    if today.short:
        minutes = min(minutes, short_minutes(session.modality, usual, rules))
    if most is not None:
        minutes = min(minutes, most)
    if session.kind is not Kind.EASY:
        minutes = min(minutes, rules.modality(session.modality)["typical"])
    elif minutes == session.minutes:
        return session
    return replace(
        session,
        kind=Kind.EASY,
        minutes=minutes,
        zones=Zones(low=minutes),
        reps=0,
        rep_minutes=0,
        tags=(),
        why=(),
    )


def possible_sports(profile: Profile, sports: Mapping[Modality, SportToday], day: date) -> list[Modality]:
    """The endurance sports of the profile that are possible that day: without any limit first, then
    in the order of preference."""
    means = [means.modality for means in profile.means if means.available(day.month)]
    left = [m for m in means if m not in _NO_ENDURANCE and sports.get(m, FREE).possible]
    return sorted(left, key=lambda m: sports.get(m, FREE).level is not Allowed.FREE)


def instead(
    session: Session,
    profile: Profile,
    sports: Mapping[Modality, SportToday],
    rules: Rules,
    longest_run: int | None = None,
) -> Session | None:
    """The same time, easy, in another sport that is possible; None if there is none.

    longest_run: minutes of the last 30 days, for the limit of a single run.
    """
    if session.kind in (Kind.RACE, Kind.STRENGTH):
        return None
    left = [m for m in possible_sports(profile, sports, session.day) if m is not session.modality]
    if not left:
        return None
    modality = left[0]
    minutes = min(session.minutes, rules.modality(modality)["easy_max"])
    if modality in RUN_LIKE:
        run, step = rules["run"], rules["advice"]["round_to"]
        most = longest_run * run["spike_factor"] if longest_run else run["unknown_history_cap_min"]
        minutes = min(minutes, step * int(most / step))
    if sports.get(modality, FREE).short:
        minutes = min(minutes, short_minutes(modality, None, rules))
    injured = sports.get(session.modality, FREE).level is Allowed.NO
    return replace(
        session,
        modality=modality,
        kind=Kind.EASY,
        minutes=minutes,
        zones=Zones(low=minutes),
        discipline=None,
        reps=0,
        rep_minutes=0,
        tags=(),
        why=(rules["injury"]["rule"], "tid_mostly_low") if injured else ("tid_mostly_low",),
        indoor=modality is Modality.BIKE and session.day.month in profile.indoor_months,
    )
