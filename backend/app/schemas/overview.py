"""What other apps read with a key (app/api/contract.py): fields are only added, never changed."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.activities import SportGroup

SessionKind = Literal["easy", "long", "threshold", "intervals", "strength"]
Level = Literal["good", "easy", "rest"]


class PlannedSession(BaseModel):
    id: int
    sport: SportGroup
    kind: SessionKind
    minutes: int
    # Matched with an activity of that day, or ticked off by hand
    done: bool


class DoneActivity(BaseModel):
    """An activity; null = Garmin has no value for it."""

    id: int
    sport: SportGroup
    minutes: int
    meters: float | None
    load: int | None
    # On the clock of the place, without a zone
    started_at: datetime


class OverviewWeek(BaseModel):
    """The week of the asked day, Monday to Sunday."""

    model_config = ConfigDict(populate_by_name=True)

    start: date = Field(alias="from")
    end: date = Field(alias="to")
    minutes_done: int
    # null without a plan for this week
    minutes_planned: int | None
    load: int | None


class DayTotal(BaseModel):
    date: date
    minutes: int
    # null = trained, but Garmin has no load for it
    load: int | None


class OverviewGoal(BaseModel):
    name: str
    date: date
    days_left: int


class OverviewReadiness(BaseModel):
    level: Level


class OverviewToday(BaseModel):
    date: date
    planned: list[PlannedSession]
    done: list[DoneActivity]
    week: OverviewWeek
    # 28 days, the asked one last
    last_days: list[DayTotal]
    goal: OverviewGoal | None
    readiness: OverviewReadiness | None


class OverviewDay(BaseModel):
    date: date
    planned: list[PlannedSession]
    done: list[DoneActivity]


class OverviewDays(BaseModel):
    today: date
    start: date
    end: date
    days: list[OverviewDay]
