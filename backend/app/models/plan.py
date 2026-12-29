"""The training plan: what it is for, what the person brings, and the weeks made from it.

It is for a main race (SeasonGoal), or for some weeks with a focus and no race (PlanBlock); races on
the way (PlanRace) go with both.

The frame of the season is not stored: it follows from goal, profile and the rule book at any time
(app/services/planning). A week is stored once it is made, because from then on it belongs to the
person: sessions are moved, skipped, done.
"""

from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base

STATE_SKIPPED = "skipped"
STATE_DONE = "done"


class SeasonGoal(Base):
    __tablename__ = "season_goals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    # As in the rule book: "triathlon", "olympic"
    sport: Mapped[str] = mapped_column(String(32), nullable=False)
    format: Mapped[str] = mapped_column(String(32), nullable=False)
    day: Mapped[date] = mapped_column(Date, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    # Monday of the first week of the season: the frame is counted from here
    starts_on: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class PlanBlock(Base):
    """Weeks without a race to aim at. The rows of a person follow each other: one that renews itself
    adds the next when it is over, so what was planned stays known."""

    __tablename__ = "plan_blocks"
    __table_args__ = (UniqueConstraint("user_id", "starts_on", name="uq_plan_blocks_user_start"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    # As in the rule book: "running", "threshold"
    sport: Mapped[str] = mapped_column(String(32), nullable=False)
    focus: Mapped[str] = mapped_column(String(16), nullable=False)
    weeks: Mapped[int] = mapped_column(Integer, nullable=False)
    # Until further notice: the next one follows by itself
    renews: Mapped[bool] = mapped_column(Boolean, nullable=False)
    # Endurance hours a week it starts from; NULL = those of the profile
    hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    # A Monday
    starts_on: Mapped[date] = mapped_column(Date, nullable=False)
    # The Monday from which it does not count any more; NULL = it runs to its end
    ended_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Why this focus, as the app suggested it ("after_base") with its numbers; NULL = the person's own choice
    reason: Mapped[str | None] = mapped_column(String(32), nullable=True)
    numbers: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class PlanRace(Base):
    """A race on the way: the plan makes room for it and goes on."""

    __tablename__ = "plan_races"
    __table_args__ = (UniqueConstraint("user_id", "day", name="uq_plan_races_user_day"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    sport: Mapped[str] = mapped_column(String(32), nullable=False)
    format: Mapped[str] = mapped_column(String(32), nullable=False)
    day: Mapped[date] = mapped_column(Date, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    # How long it will probably take; NULL = as long as usual for the distance
    minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class TrainingProfile(Base):
    __tablename__ = "training_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    hours_now: Mapped[float] = mapped_column(Float, nullable=False)
    hours_peak: Mapped[float] = mapped_column(Float, nullable=False)
    # Weekdays, 0 = Monday
    days: Mapped[list[int]] = mapped_column(JSON, nullable=False)
    long_day: Mapped[int] = mapped_column(Integer, nullable=False)
    # In the order of preference: {"modality", "months": [1…12] | null, "min_sessions", "max_sessions" | null}
    means: Mapped[list[dict]] = mapped_column(JSON, nullable=False)
    # What the person knows about their thresholds: {"heart_rate": {"value": 168, "day": "2026-12-21"}, …}
    thresholds: Mapped[dict] = mapped_column(JSON, nullable=False)
    # The last day of training before the break that was asked about last ("keep the goal or start anew?")
    pause_answered: Mapped[date | None] = mapped_column(Date, nullable=True)


class PlanWeek(Base):
    """A week that was made, with what the frame said then."""

    __tablename__ = "plan_weeks"
    __table_args__ = (UniqueConstraint("user_id", "start", name="uq_plan_weeks_user_start"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    start: Mapped[date] = mapped_column(Date, nullable=False)
    phase: Mapped[str] = mapped_column(String(16), nullable=False)
    # What a week without a race to aim at works on; NULL on the way to one
    focus: Mapped[str | None] = mapped_column(String(16), nullable=True)
    recovery: Mapped[bool] = mapped_column(Boolean, nullable=False)
    # Codes of the planner ("left_out:run:1"); the interface turns the ones that matter into sentences
    notes: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    rules_version: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    sessions: Mapped[list["PlanSession"]] = relationship(
        back_populates="week", cascade="all, delete-orphan", passive_deletes=True
    )


class PlanSession(Base):
    __tablename__ = "plan_sessions"
    __table_args__ = (Index("ix_plan_sessions_user_day", "user_id", "day"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    week_id: Mapped[int] = mapped_column(ForeignKey("plan_weeks.id", ondelete="CASCADE"), nullable=False, index=True)
    # Made once with the week: a calendar that subscribed recognizes a moved session by it
    uid: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    day: Mapped[date] = mapped_column(Date, nullable=False)
    # Where the planner put it; another day means: moved by hand
    planned_day: Mapped[date] = mapped_column(Date, nullable=False)
    modality: Mapped[str] = mapped_column(String(16), nullable=False)
    # Group of sports as for activities: what a session is compared with
    group: Mapped[str] = mapped_column("sport_group", String(16), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    # Of a race
    name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    discipline: Mapped[str | None] = mapped_column(String(16), nullable=True)
    zone_low: Mapped[float] = mapped_column(Float, nullable=False)
    zone_mid: Mapped[float] = mapped_column(Float, nullable=False)
    zone_high: Mapped[float] = mapped_column(Float, nullable=False)
    reps: Mapped[int] = mapped_column(Integer, nullable=False)
    rep_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    indoor: Mapped[bool] = mapped_column(Boolean, nullable=False)
    tags: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    # Rules of the rule book behind this session
    why: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    # Said by the person: "skipped" or "done"; NULL = an activity of that day and sport decides
    state: Mapped[str | None] = mapped_column(String(16), nullable=True)
    changed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    # What the balance of a day made of it, and how it was before, so it can be taken back
    # (app/services/adaptation.py); NULL = as planned. Never says why: that would tell of an illness
    adaptation: Mapped[dict | None] = mapped_column(JSON(none_as_null=True), nullable=True)

    week: Mapped[PlanWeek] = relationship(back_populates="sessions")

    @property
    def moved(self) -> bool:
        return self.day != self.planned_day
