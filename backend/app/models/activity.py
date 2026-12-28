"""What was trained: one row per activity, taken over from Garmin.

Garmin's answer itself is not kept, and neither is where an activity started or its title, which
usually names the place. A value Garmin did not measure is NULL, never 0.
"""

from datetime import date, datetime

from sqlalchemy import BigInteger, Date, DateTime, Float, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base

ZONES = 5


class Activity(Base):
    __tablename__ = "activities"
    __table_args__ = (
        UniqueConstraint("user_id", "garmin_id", name="uq_activities_user_garmin"),
        Index("ix_activities_user_started", "user_id", "started_local"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    garmin_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    # Garmin's kind ("indoor_cycling") and the group whose colour it wears (services/activity_groups.py)
    type_key: Mapped[str] = mapped_column(String(60), nullable=False)
    group: Mapped[str] = mapped_column("sport_group", String(16), nullable=False)
    # On the clock of the place, without a zone; day is its calendar day
    started_local: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    day: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    # UTC
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    moving_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    meters: Mapped[float | None] = mapped_column(Float, nullable=True)
    climb_meters: Mapped[float | None] = mapped_column(Float, nullable=True)
    heart_rate: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_heart_rate: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Seconds in Garmin's five heart rate zones: all of them, or none
    zone1: Mapped[int | None] = mapped_column(Integer, nullable=True)
    zone2: Mapped[int | None] = mapped_column(Integer, nullable=True)
    zone3: Mapped[int | None] = mapped_column(Integer, nullable=True)
    zone4: Mapped[int | None] = mapped_column(Integer, nullable=True)
    zone5: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Garmin's training load of this activity
    load: Mapped[float | None] = mapped_column(Float, nullable=True)
    # How hard it was for the person, 0 to 10, as they say themselves; the sync never touches it
    exertion: Mapped[int | None] = mapped_column(Integer, nullable=True)
    power: Mapped[int | None] = mapped_column(Integer, nullable=True)
    normalized_power: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sets: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reps: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Not in Garmin's answer any more: gone for good once a second sync misses it as well
    missing_since: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    @property
    def zones(self) -> list[int] | None:
        values = [getattr(self, f"zone{number}") for number in range(1, ZONES + 1)]
        return None if any(value is None for value in values) else values
