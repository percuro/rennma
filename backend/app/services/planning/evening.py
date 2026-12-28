"""The evening: when to go to bed for the usual sleep, and whether training ended late."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from statistics import median

from .rules import Rules

_DAY = 24 * 60


@dataclass(frozen=True)
class SleepTimes:
    """One night: when it began and ended by the clock of the place."""

    start: datetime
    end: datetime


@dataclass(frozen=True)
class Bedtime:
    """at: minutes since midnight of the day the evening belongs to; past midnight it is over 24 hours."""

    at: int
    wake: int
    sleep_minutes: int


def bedtime(nights: Sequence[SleepTimes], sleeps: Sequence[int], tomorrow: date, rules: Rules) -> Bedtime | None:
    """When to go to bed to have slept as usual, and at least the least, at the usual time to get up.

    sleeps: seconds slept in the last weeks. None while there are too few nights. Work days and the
    weekend have their own time to get up, as soon as there are enough of tomorrow's kind.
    """
    book = rules["evening"]
    if len(nights) < book["min_nights"] or not sleeps:
        return None
    weekend = tomorrow.weekday() >= 5
    same = [n for n in nights if (n.end.weekday() >= 5) == weekend]
    chosen = same if len(same) >= book["split_from"] else nights
    wake = median(n.end.hour * 60 + n.end.minute for n in chosen)
    sleep = max(median(sleeps) / 60, book["least_sleep_hours"] * 60)
    step = book["round_to"]
    return Bedtime(
        at=step * round((_DAY + wake - sleep) / step), wake=step * round(wake / step), sleep_minutes=round(sleep)
    )


def usual_start(nights: Sequence[SleepTimes], rules: Rules) -> int | None:
    """The usual time to fall asleep in minutes since midnight of the evening before the night."""
    if len(nights) < rules["evening"]["min_nights"]:
        return None

    def minutes(night: SleepTimes) -> float:
        evening = datetime.combine(night.end.date() - timedelta(days=1), datetime.min.time())
        return (night.start - evening).total_seconds() / 60

    return round(median(minutes(n) for n in nights))


def trained_late(ended: datetime, day: date, usual: int | None, rules: Rules) -> bool:
    """Whether training of that day ended less than four hours before the usual time to fall asleep."""
    if usual is None:
        return False
    end = (ended - datetime.combine(day, datetime.min.time())).total_seconds() / 60
    return usual - end < rules["evening"]["gap_hours"] * 60
