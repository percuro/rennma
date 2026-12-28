"""The challenge of a day: one of three suggestions, chosen by the person, or none.

The ready ones are texts of the app (app/services/challenges.py); here are the person's own ones,
which ready ones they do not want, and what they chose on a day. No streaks and no points.
"""

from datetime import date, datetime, time

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, String, Time, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class OwnChallenge(Base):
    __tablename__ = "own_challenges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    text: Mapped[str] = mapped_column(String(120), nullable=False)
    # "everyday", "recovery" or "habit"
    topic: Mapped[str] = mapped_column(String(16), nullable=False)
    # How often on the day; 1 = ticked, more = counted
    times: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class DayChallenge(Base):
    """What was chosen on a day, with its text as it was then."""

    __tablename__ = "day_challenges"
    __table_args__ = (UniqueConstraint("user_id", "day", name="uq_day_challenges_user_day"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    day: Mapped[date] = mapped_column(Date, nullable=False)
    # Of a ready one; "own:7" for one of the person's; NULL = none today
    key: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # Of an own one; the ready ones have their texts in the app, in both languages
    text: Mapped[str | None] = mapped_column(String(120), nullable=True)
    topic: Mapped[str | None] = mapped_column(String(16), nullable=True)
    # What Garmin checks: "steps", "floors", "sleep" (seconds, of the following night); NULL = ticked by hand
    measure: Mapped[str | None] = mapped_column(String(16), nullable=True)
    # Of the measure; without one how often it is to be done, NULL = once
    target: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Done so far, for those counted by hand
    count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    done: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class DaySettings(Base):
    """How a person wants their days: challenges and the times of the notifications."""

    __tablename__ = "day_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    # Keys of ready challenges the person does not want to see
    challenges_off: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    # Until when the morning waits for the night, and when the evening is there (the instance's clock);
    # NULL = as it comes (app/services/day_settings.py)
    morning_latest: Mapped[time | None] = mapped_column(Time, nullable=True)
    evening_at: Mapped[time | None] = mapped_column(Time, nullable=True)
    # The days of the last notifications, so that none comes twice
    morning_sent_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    evening_sent_on: Mapped[date | None] = mapped_column(Date, nullable=True)
