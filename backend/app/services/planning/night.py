"""The last night against the athlete's own nights: sleep and resting heart rate count only together."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import fmean, pstdev

from .rules import Rules


@dataclass(frozen=True)
class Night:
    """usual_sleep in seconds and usual_pulse are None while there are too few nights to say."""

    short: bool = False
    pulse_high: bool = False
    usual_sleep: float | None = None
    usual_pulse: float | None = None

    @property
    def poor(self) -> bool:
        return self.short and self.pulse_high


def judge_night(
    sleep: int | None, pulse: int | None, sleeps: Sequence[int], pulses: Sequence[int], rules: Rules
) -> Night:
    """sleep in seconds; sleeps and pulses are the nights before this one, without the sick days."""
    book = rules["night"]
    usual_sleep = fmean(sleeps) if len(sleeps) >= book["min_nights"] else None
    usual_pulse = fmean(pulses) if len(pulses) >= book["min_nights"] else None
    short = high = False
    if sleep is not None:
        limit = book["short_hours"] * 3600
        if usual_sleep is not None:
            limit = max(limit, usual_sleep - book["below_usual_hours"] * 3600)
        short = sleep < limit
    if pulse is not None and usual_pulse is not None:
        high = pulse >= usual_pulse + max(book["pulse_sd"] * pstdev(pulses), book["pulse_beats"])
    return Night(short, high, usual_sleep, usual_pulse)
