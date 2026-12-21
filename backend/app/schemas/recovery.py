"""How the person is today, and what that means for today's session (internal)."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.overview import Level
from app.schemas.plan import SessionRow


class FeelingWrite(BaseModel):
    # 1 (bad) to 5 (very good); null takes it back
    feeling: int | None = Field(ge=1, le=5)


class DayRead(BaseModel):
    """null = Garmin has no value for it."""

    day: date
    sleep_seconds: int | None
    sleep_score: int | None
    hrv: int | None
    resting_heart_rate: int | None
    battery_low: int | None
    battery_high: int | None
    battery_last: int | None


class HrvRead(BaseModel):
    # Mean of the last seven nights; null with too few of them
    week_mean: float | None
    # The person's own normal range; null while there are too few nights
    low: float | None
    high: float | None
    # Nights with a value within the last 28, and how many a range needs
    nights: int
    needed: int
    # Garmin itself is still learning too
    learning: bool


class ReadinessRead(BaseModel):
    # null = neither an impression nor an HRV that says anything
    level: Level | None
    feeling: int | None
    # What the level is based on
    based_on: list[Literal["feeling", "hrv"]]


class SuggestionRead(BaseModel):
    action: Literal["keep", "easier", "rest"]
    session: SessionRow
    # easier: how long the easy one is
    minutes: int | None
    # Why, as codes ("hrv_low_feeling_good")
    notes: list[str]


class RecoveryRead(BaseModel):
    today: date
    readiness: ReadinessRead
    # null when nothing is planned today or all of it is done
    suggestion: SuggestionRead | None
    hrv: HrvRead
    # Seven days, today last
    days: list[DayRead]
