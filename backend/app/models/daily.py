"""How a person was on a day: what the watch measured in the night and what they say themselves.

Only what the pages show is kept, one row a day. A value Garmin did not measure is NULL, never 0;
floors are the one value where a measured 0 is an ordinary day.
"""

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class DailyValues(Base):
    __tablename__ = "daily_values"
    __table_args__ = (UniqueConstraint("user_id", "day", name="uq_daily_values_user_day"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    # A night belongs to the day it ends on, as at Garmin
    day: Mapped[date] = mapped_column(Date, nullable=False)
    sleep_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Garmin's score, 0 to 100
    sleep_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Mean of the night in milliseconds
    hrv: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Garmin has no range of its own for this person yet
    hrv_learning: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    resting_heart_rate: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # When the sleep began and ended, by the clock on the wall
    sleep_start: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    sleep_end: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    steps: Mapped[int | None] = mapped_column(Integer, nullable=True)
    floors: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Garmin's stress of the day, 0 to 100
    stress: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Body Battery: the lowest and the highest of the day, and the last one Garmin had
    battery_low: Mapped[int | None] = mapped_column(Integer, nullable=True)
    battery_high: Mapped[int | None] = mapped_column(Integer, nullable=True)
    battery_last: Mapped[int | None] = mapped_column(Integer, nullable=True)
    battery_charged: Mapped[int | None] = mapped_column(Integer, nullable=True)
    battery_drained: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # The person's own impression, 1 (bad) to 5 (very good)
    feeling: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # They would rather not say; so the question is not put again, on no device
    feeling_skipped: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
