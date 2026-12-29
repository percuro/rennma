"""What was trained, summed up: by day, week, month and group of sports."""

from collections import defaultdict
from datetime import date, datetime, timedelta

from fastapi import status
from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models.activity import Activity
from app.models.user import User
from app.schemas.activities import (
    ActivityPage,
    ActivityRead,
    ActivityRow,
    Bucket,
    GroupTotal,
    HistoryRead,
    LoadRead,
    Part,
    Span,
    TodayRead,
    WeekBucket,
)
from app.services.activity_groups import GROUPS

LOAD_WEEKS = 6
# What the last seven days are compared with: the days shown on the training DNA (frontend: lib/dna.ts, `summary`)
COMPARED_DAYS = 28
# Fewer known days than this say nothing about what is usual
USUAL_FROM = 14
# So much more or less is worth a word
MARGIN = 0.15
MONTHS = 12
WEEKS = {"4w": 4, "12w": 12}


def monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


def month_start(day: date, months: int = 0) -> date:
    """The first of the month, `months` after that of `day`."""
    index = day.year * 12 + day.month - 1 + months
    return date(index // 12, index % 12 + 1, 1)


class HistoryService:
    def __init__(self, db: Session, user: User):
        self.db = db
        self.user = user

    def _by_day(self, start: date, end: date) -> dict[tuple[date, str], tuple[int, float, int, float | None]]:
        """Seconds, meters, number and load of each day and group, both days included."""
        rows = self.db.execute(
            select(
                Activity.day,
                Activity.group,
                func.sum(Activity.seconds),
                func.coalesce(func.sum(Activity.meters), 0.0),
                func.count(),
                func.sum(Activity.load),
            )
            .where(Activity.user_id == self.user.id, Activity.day >= start, Activity.day <= end)
            .group_by(Activity.day, Activity.group)
        )
        return {(day, group): (seconds, meters, count, load) for day, group, seconds, meters, count, load in rows}

    @staticmethod
    def _bucket(days: dict, start: date, end: date) -> Bucket:
        seconds: dict[str, int] = defaultdict(int)
        for (day, group), values in days.items():
            if start <= day <= end:
                seconds[group] += values[0]
        return Bucket(
            start=start,
            end=end,
            seconds=sum(seconds.values()),
            parts=[Part(group=group, seconds=seconds[group]) for group in GROUPS if seconds.get(group)],
        )

    def _load(self, days: dict, today: date) -> LoadRead | None:
        """Only what is known: a day trained without a value is a gap, one without training a load of 0,
        and what lies before the first activity is neither."""
        since = self.db.scalar(select(func.min(Activity.day)).where(Activity.user_id == self.user.id))
        if since is None:
            return None

        def load(day: date) -> float | None:
            done = [values for (of, _), values in days.items() if of == day]
            known = [values[3] for values in done if values[3] is not None]
            return sum(known) if known else 0 if not done and day >= since else None

        loads = [load(today - timedelta(days=n)) for n in reversed(range(COMPARED_DAYS))]
        if loads[-1] == 0:
            loads.pop()
        week = [value for value in loads[-7:] if value is not None]
        before = [value for value in loads[:-7] if value is not None]
        if not week:
            return None
        usual = sum(before) / len(before) * 7 if len(before) >= USUAL_FROM else None
        trend = None
        if usual:
            share = sum(week) / usual
            trend = "more" if share > 1 + MARGIN else "less" if share < 1 - MARGIN else "usual"
        return LoadRead(week=round(sum(week)), usual=None if usual is None else round(usual), trend=trend)

    def today(self, today: date) -> TodayRead:
        this_week = monday(today)
        starts = [this_week - timedelta(weeks=n) for n in reversed(range(LOAD_WEEKS))]
        days = self._by_day(starts[0], this_week + timedelta(days=6))
        weeks = []
        for start in starts:
            end = start + timedelta(days=6)
            loads = [values[3] for (day, _), values in days.items() if start <= day <= end and values[3] is not None]
            bucket = self._bucket(days, start, end)
            weeks.append(WeekBucket(**bucket.model_dump(), load=round(sum(loads)) if loads else None))
        last = self.db.scalar(self._newest_first().limit(1))
        week_days = [this_week + timedelta(days=n) for n in range(7)]
        return TodayRead(
            date=today,
            days=[self._bucket(days, day, day) for day in week_days],
            seconds=weeks[-1].seconds,
            weeks=weeks,
            load=self._load(days, today),
            last=ActivityRow.model_validate(last) if last is not None else None,
        )

    def history(self, span: Span, today: date) -> HistoryRead:
        if span == "year":
            unit = "month"
            starts = [month_start(today, -n) for n in reversed(range(MONTHS))]
            ends = [month_start(start, 1) - timedelta(days=1) for start in starts]
        else:
            unit = "week"
            starts = [monday(today) - timedelta(weeks=n) for n in reversed(range(WEEKS[span]))]
            ends = [start + timedelta(days=6) for start in starts]
        days = self._by_day(starts[0], ends[-1])
        totals = []
        for group in GROUPS:
            values = [value for (_, of), value in days.items() if of == group]
            if values:
                totals.append(
                    GroupTotal(
                        group=group,
                        seconds=sum(value[0] for value in values),
                        meters=sum(value[1] for value in values),
                        count=sum(value[2] for value in values),
                    )
                )
        return HistoryRead(
            span=span,
            unit=unit,
            start=starts[0],
            end=ends[-1],
            seconds=sum(total.seconds for total in totals),
            meters=sum(total.meters for total in totals),
            count=sum(total.count for total in totals),
            buckets=[self._bucket(days, start, end) for start, end in zip(starts, ends, strict=True)],
            groups=sorted(totals, key=lambda total: -total.seconds),
        )

    # --- Single activities ----------------------------------------------------

    def _newest_first(self):
        return (
            select(Activity)
            .where(Activity.user_id == self.user.id)
            .order_by(Activity.started_local.desc(), Activity.id.desc())
        )

    def page(self, before: str | None, limit: int) -> ActivityPage:
        query = self._newest_first()
        if before is not None:
            moment, number = _cursor(before)
            query = query.where(
                or_(
                    Activity.started_local < moment,
                    and_(Activity.started_local == moment, Activity.id < number),
                )
            )
        found = list(self.db.scalars(query.limit(limit + 1)))
        page = found[:limit]
        more = len(found) > limit
        return ActivityPage(
            activities=[ActivityRow.model_validate(activity) for activity in page],
            next_before=f"{page[-1].started_local.isoformat()}_{page[-1].id}" if more else None,
        )

    def get(self, activity_id: int) -> ActivityRead:
        activity = self.db.get(Activity, activity_id)
        # Somebody else's is as unknown as one that does not exist
        if activity is None or activity.user_id != self.user.id:
            raise AppError(status.HTTP_404_NOT_FOUND, "activity_not_found", "Activity not found")
        return ActivityRead.model_validate(activity)

    def rate(self, activity_id: int, exertion: int | None) -> ActivityRead:
        """How hard it was for the person; the sync never touches it."""
        activity = self.get(activity_id)
        self.db.execute(
            update(Activity)
            .where(Activity.id == activity_id, Activity.user_id == self.user.id)
            .values(exertion=exertion)
        )
        self.db.commit()
        return activity.model_copy(update={"exertion": exertion})


def _cursor(value: str) -> tuple[datetime, int]:
    moment, _, number = value.rpartition("_")
    try:
        return datetime.fromisoformat(moment).replace(tzinfo=None), int(number)
    except ValueError as exc:
        raise AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_cursor", "Unknown page") from exc
