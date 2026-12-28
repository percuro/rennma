from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SportGroup = Literal["swim", "bike", "run", "strength", "other"]
Span = Literal["4w", "12w", "year"]


class ActivityRow(BaseModel):
    """An activity in a list."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    type_key: str
    group: SportGroup
    # On the clock of the place, without a zone
    started_local: datetime
    seconds: int
    meters: float | None
    # How hard it was, 0 to 10, as the person says themselves; null = not said
    exertion: int | None = None


class ExertionWrite(BaseModel):
    exertion: int | None = Field(ge=0, le=10)


class ActivityRead(ActivityRow):
    """Everything about one activity; null = Garmin has no value for it."""

    moving_seconds: int | None
    climb_meters: float | None
    heart_rate: int | None
    max_heart_rate: int | None
    # Seconds in the five heart rate zones
    zones: list[int] | None
    load: float | None
    power: int | None
    normalized_power: int | None
    sets: int | None
    reps: int | None


class ActivityPage(BaseModel):
    activities: list[ActivityRow]
    # Pass as `before` for the next page; null at the end
    next_before: str | None


class Part(BaseModel):
    group: SportGroup
    seconds: int


class Bucket(BaseModel):
    """A day, a week (from Monday) or a month, with its time by group; groups without any are left out."""

    start: date
    end: date
    seconds: int
    parts: list[Part]


class WeekBucket(Bucket):
    # The sum of Garmin's training load; null when no activity of the week has one
    load: int | None


class GroupTotal(BaseModel):
    group: SportGroup
    count: int
    seconds: int
    meters: float


class HistoryRead(BaseModel):
    span: Span
    unit: Literal["week", "month"]
    start: date
    end: date
    seconds: int
    meters: float
    count: int
    buckets: list[Bucket]
    groups: list[GroupTotal]


class TodayRead(BaseModel):
    date: date
    # Monday to Sunday of this week
    days: list[Bucket]
    seconds: int
    # Six weeks, the running one last
    weeks: list[WeekBucket]
    last: ActivityRow | None
