"""What other apps read with a key (app/api/contract.py): fields are only added, never changed."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.activities import SportGroup

SessionKind = Literal["easy", "long", "threshold", "intervals", "strength", "race"]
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


class OverviewAdvice(BaseModel):
    """How intense a day without a plan may be."""

    level: Literal["rest", "easy", "steady", "hard"]
    # null: nothing known yet to go by, or a day of rest
    sport: SportGroup | None
    minutes_from: int | None
    minutes_to: int | None


class OverviewChallenge(BaseModel):
    text: str
    # null = nobody can say yet
    done: bool | None


class OverviewBalance(BaseModel):
    """The balance of the day in short: what is suggested, never why, and nothing that was measured."""

    # The own impression comes first: until it is given or skipped, nothing is suggested. False in the evening
    asks_feeling: bool
    # Only without a plan for this week
    advice: OverviewAdvice | None
    # With a plan: what is suggested for today's session and not decided yet; null = as planned
    session: Literal["easier", "rest"] | None
    # The one chosen for today, in the language of the request (Accept-Language)
    challenge: OverviewChallenge | None


class OverviewToday(BaseModel):
    date: date
    planned: list[PlannedSession]
    done: list[DoneActivity]
    week: OverviewWeek
    # 28 days, the asked one last
    last_days: list[DayTotal]
    goal: OverviewGoal | None
    readiness: OverviewReadiness | None
    # null for tomorrow
    balance: OverviewBalance | None


class Workout(BaseModel):
    """An activity in a few numbers; null = not known."""

    id: int
    date: date
    sport: SportGroup
    minutes: int
    km: float | None
    # 0 easy to 4 very hard (services/intensity.py)
    intensity: int | None = Field(ge=0, le=4)
    load: int | None


class OverviewWorkouts(BaseModel):
    today: date
    # The oldest first
    workouts: list[Workout]


class OverviewDay(BaseModel):
    date: date
    planned: list[PlannedSession]
    done: list[DoneActivity]


class OverviewDays(BaseModel):
    today: date
    start: date
    end: date
    days: list[OverviewDay]
