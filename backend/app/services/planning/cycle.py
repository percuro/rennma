"""The menstrual cycle, for one thing only: comparing a night with nights of the same half.

In the second half the HRV is lower and the resting heart rate higher without anybody being less
recovered. Nothing here predicts a day, and no training depends on a phase.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import pairwise
from statistics import fmean

from .rules import Rules

FIRST, SECOND = 1, 2


@dataclass(frozen=True)
class Comparison:
    """What a night is compared with.

    normal: the nights the own range is made from. week: the nights that make up today's value.
    by_half: only nights of the same half of the cycle. doubtful: a low value may come from the cycle.
    """

    normal: tuple[float, ...]
    week: tuple[float, ...]
    by_half: bool = False
    doubtful: bool = False


def _lengths(starts: Sequence[date], rules: Rules) -> list[int]:
    """The lengths that can be one cycle; between the others an entry is missing."""
    book = rules["cycle"]
    lengths = [(b - a).days for a, b in pairwise(starts)]
    return [n for n in lengths if book["shortest_days"] <= n <= book["longest_days"]][-book["last_cycles"] :]


def _half(starts: Sequence[date], day: date, usual: float, rules: Rules) -> int | None:
    """Which half a day lies in; None if that cannot be said."""
    book = rules["cycle"]
    before = [start for start in starts if start <= day]
    if not before:
        return None
    following = next((start for start in starts if start > day), None)
    if following is not None:
        length = (following - before[-1]).days
        if not book["shortest_days"] <= length <= book["longest_days"]:
            return None
        return SECOND if (following - day).days <= book["second_half_days"] else FIRST
    number = (day - before[-1]).days + 1
    if number > usual + book["overdue_days"]:
        return None
    return SECOND if number > usual - book["second_half_days"] else FIRST


def compare(
    nights: Mapping[date, float], starts: Iterable[date], day: date, window: int, baseline: int, rules: Rules
) -> Comparison:
    """The nights to compare today's value with.

    nights: day → value, without the sick days, further back than the baseline if there are more.
    starts: the first days of the periods that were entered. window and baseline in days.
    """
    book, starts = rules["cycle"], sorted({start for start in starts if start <= day})
    recent = {on: value for on, value in nights.items() if on <= day}
    normal = tuple(v for on, v in sorted(recent.items()) if on > day - timedelta(days=baseline))
    week = {on: v for on, v in sorted(recent.items()) if on > day - timedelta(days=window)}
    usual_way = Comparison(normal, tuple(week.values()))
    lengths = _lengths(starts, rules)
    usual = fmean(lengths) if lengths else book["default_days"]
    half = _half(starts, day, usual, rules)
    if half is None or (lengths and max(lengths) - min(lengths) > book["max_spread_days"]):
        return usual_way
    halves = {on: _half(starts, on, usual, rules) for on in recent}
    if len(lengths) >= book["min_cycles"]:
        # As many cycles back as the comparison needs, and the running one
        since = starts[-book["min_cycles"] - 1]
        same = tuple(v for on, v in sorted(recent.items()) if on >= since and halves[on] == half)
        now = tuple(v for on, v in week.items() if halves[on] == half)
        if len(same) >= book["min_nights"] and len(now) >= book["week_nights"]:
            return Comparison(same, now, by_half=True)
    second = sum(halves[on] == SECOND for on in week)
    return Comparison(
        normal, usual_way.week, doubtful=half == SECOND or second > sum(halves[on] == FIRST for on in week)
    )
