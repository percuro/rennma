"""When a person's morning and evening are: until when the morning waits for the night, and when the
evening is there. All times are on the clock of the instance (DEFAULT_TIMEZONE)."""

from datetime import date, time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.challenge import DaySettings
from app.models.daily import DailyValues

# From here on the morning looks for the night
MORNING_FROM = time(5)
MORNING_LATEST = time(9)
EVENING_AT = time(20, 30)
# What can be chosen. The evening balance starts at 18:00 (balance_service.EVENING_HOUR)
MORNING_RANGE = (time(5, 30), time(12))
EVENING_RANGE = (time(18), time(23, 30))


def find(db: Session, user_id: int) -> DaySettings | None:
    return db.scalar(select(DaySettings).where(DaySettings.user_id == user_id))


def find_or_add(db: Session, user_id: int) -> DaySettings:
    """The caller commits."""
    settings = find(db, user_id)
    if settings is None:
        settings = DaySettings(user_id=user_id, challenges_off=[])
        db.add(settings)
    return settings


def morning_latest(settings: DaySettings | None) -> time:
    return MORNING_LATEST if settings is None or settings.morning_latest is None else settings.morning_latest


def evening_at(settings: DaySettings | None) -> time:
    return EVENING_AT if settings is None or settings.evening_at is None else settings.evening_at


def latest_mornings(db: Session) -> dict[int, time]:
    """Who chose another end of the morning than MORNING_LATEST."""
    rows = db.execute(
        select(DaySettings.user_id, DaySettings.morning_latest).where(DaySettings.morning_latest.is_not(None))
    )
    return {user_id: latest for user_id, latest in rows}


def night_is_there(db: Session, user_id: int, today: date) -> bool:
    """Whether the night that ended today has come from Garmin."""
    query = select(DailyValues.id).where(
        DailyValues.user_id == user_id, DailyValues.day == today, DailyValues.sleep_seconds.is_not(None)
    )
    return db.scalar(query) is not None
