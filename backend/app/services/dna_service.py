"""Load and recovery side by side, a pair for every day: what the training DNA is drawn from.

Two strands, no score made of them. Load is Garmin's, added up. Recovery is the mean HRV of the
week up to that day, as a place in the person's own normal range (the same two numbers the form of
the day rests on), with the sleep beside it. What nobody measured stays a gap.
"""

from collections import defaultdict
from datetime import date, timedelta
from statistics import fmean

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.models.daily import DailyValues
from app.schemas.recovery import DnaDay, DnaRead, DnaSpan
from app.services import planning
from app.services.plan_blocks import rules
from app.services.recovery_service import WEEK_NIGHTS

SPANS = {"4w": 28, "12w": 84}
# How far outside one's range is still told apart, in half widths of the range
MOST = 3.0


def place(value: float, normal: tuple[float, float]) -> float:
    """Where a value lies: 0 in the middle of the range, -1 and 1 at its ends."""
    middle, half = (normal[0] + normal[1]) / 2, (normal[1] - normal[0]) / 2
    if half <= 0:
        return 0.0 if value == middle else MOST if value > middle else -MOST
    return round(max(-MOST, min(MOST, (value - middle) / half)), 2)


class DnaService:
    def __init__(self, db: Session, user_id: int, today: date):
        self.db = db
        self.user_id = user_id
        self.today = today

    def read(self, span: DnaSpan) -> DnaRead:
        length, book = SPANS[span], rules()
        baseline, window = book["today"]["hrv_baseline_days"], book["today"]["hrv_window_days"]
        shown = [self.today - timedelta(days=n) for n in reversed(range(length))]
        # The ranges of the first days reach back further; those without enough nights take the next one there is
        rows = {
            row.day: row
            for row in self.db.scalars(
                select(DailyValues).where(
                    DailyValues.user_id == self.user_id,
                    DailyValues.day > shown[0] - timedelta(days=baseline),
                    DailyValues.day <= self.today,
                )
            )
        }
        nights = {day: row.hrv for day, row in rows.items() if row.hrv is not None}

        def last(day: date, days: int) -> list[int]:
            return [nights[on] for n in range(days) if (on := day - timedelta(days=n)) in nights]

        ranges: dict[date, tuple[float, float]] = {}
        normal = None
        for day in reversed(shown):
            normal = planning.hrv_range(last(day, baseline), book) or normal
            if normal is not None:
                ranges[day] = normal

        trained: dict[date, list[Activity]] = defaultdict(list)
        for activity in self.db.scalars(
            select(Activity).where(
                Activity.user_id == self.user_id, Activity.day >= shown[0], Activity.day <= self.today
            )
        ):
            trained[activity.day].append(activity)
        since = self.db.scalar(select(func.min(Activity.day)).where(Activity.user_id == self.user_id))

        days = []
        for day in shown:
            row, done = rows.get(day), trained.get(day, [])
            loads = [activity.load for activity in done if activity.load is not None]
            week = last(day, window)
            mean = fmean(week) if day in nights and len(week) >= WEEK_NIGHTS else None
            known = since is not None and day >= since
            days.append(
                DnaDay(
                    day=day,
                    # Nothing trained is a load of 0; trained without a value, or before all of it, is a gap
                    load=round(sum(loads)) if loads else 0 if known and not done else None,
                    minutes=round(sum(activity.seconds for activity in done) / 60),
                    group=max(done, key=lambda a: a.seconds).group if done else None,
                    hrv=nights.get(day),
                    hrv_place=place(mean, ranges[day]) if mean is not None and day in ranges else None,
                    sleep_seconds=row.sleep_seconds if row is not None else None,
                    sleep_score=row.sleep_score if row is not None else None,
                )
            )
        return DnaRead(today=self.today, span=span, days=days)
