"""What an illness means for training: rest or easy while it lasts, then some easy days."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

from .model import Limit
from .rules import Rules


class Severity(StrEnum):
    MILD = "mild"
    SEVERE = "severe"


@dataclass(frozen=True)
class Illness:
    """well_on: the first day without it; None while it lasts."""

    start: date
    severity: Severity
    well_on: date | None = None

    def on(self, day: date) -> bool:
        return self.start <= day and (self.well_on is None or day < self.well_on)

    def days(self, day: date) -> int:
        """How many days it has lasted up to and with this one."""
        end = day if self.well_on is None else min(day, self.well_on - timedelta(days=1))
        return max(0, (end - self.start).days + 1)

    def easy_until(self, rules: Rules) -> date | None:
        """The last of the easy days after it; None while it lasts."""
        if self.well_on is None:
            return None
        book = rules["illness"]
        easy = book["mild_days"]
        if self.severity is Severity.SEVERE:
            easy = min(max(self.days(self.well_on), easy), book["severe_max"])
        return self.well_on + timedelta(days=easy - 1)


@dataclass(frozen=True)
class IllnessToday:
    """What holds on a day.

    limit: None if nothing does. days: how long the running illness has lasted. easy_until: the last
    easy day, once it is over. long: it lasted (or lasts) so long that the plan should be made anew.
    see_doctor: it has gone on for so long that somebody should look at it.
    """

    limit: Limit | None = None
    ill: bool = False
    severity: Severity | None = None
    days: int = 0
    easy_until: date | None = None
    long: bool = False
    see_doctor: bool = False


def illness_today(illnesses: Iterable[Illness], day: date, rules: Rules) -> IllnessToday:
    """A running illness goes before one that is over, a severe one before a mild one."""
    book, known = rules["illness"], list(illnesses)
    running = sorted((i for i in known if i.on(day)), key=lambda i: (i.severity is not Severity.SEVERE, i.start))
    if running:
        found, days = running[0], max(i.days(day) for i in running)
        severe = found.severity is Severity.SEVERE
        return IllnessToday(
            limit=Limit.REST if severe else Limit.EASY,
            ill=True,
            severity=found.severity,
            days=days,
            long=days >= book["replan_days"],
            see_doctor=days >= book["doctor_days"],
        )
    over = [(until, i) for i in known if i.well_on and i.well_on <= day and (until := i.easy_until(rules)) >= day]
    if not over:
        return IllnessToday()
    until = max(end for end, _ in over)
    return IllnessToday(
        limit=Limit.EASY, easy_until=until, long=any(i.days(day) >= book["replan_days"] for _, i in over)
    )
