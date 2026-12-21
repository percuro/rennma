"""The training plan as the web app reads and changes it (internal, app/api/contract.py)."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.activities import ActivityRow, SportGroup

# What can be planned; "other" of the rule book has no plan
MeansModality = Literal["run", "trail", "bike", "swim", "xc_classic", "xc_skate", "strength"]
SessionKind = Literal["easy", "long", "threshold", "intervals", "strength"]
Phase = Literal["general", "build", "specific", "taper"]
# missed: the day is over and nothing was done
SessionState = Literal["planned", "done", "skipped", "missed"]
Lang = Literal["de", "en"]

Weekday = Annotated[int, Field(ge=0, le=6)]
Month = Annotated[int, Field(ge=1, le=12)]
Hours = Annotated[float, Field(ge=1, le=30)]


class GoalWrite(BaseModel):
    sport: str = Field(max_length=32)
    format: str = Field(max_length=32)
    day: date
    name: str = Field(default="", max_length=80)


class GoalRead(BaseModel):
    sport: str
    format: str
    day: date
    name: str
    days_left: int


class MeansEntry(BaseModel):
    """In the order of preference. months: null = all year; max_sessions: null = as many as fit."""

    modality: MeansModality
    months: list[Month] | None = Field(default=None, min_length=1, max_length=12)
    min_sessions: int = Field(default=0, ge=0, le=7)
    max_sessions: int | None = Field(default=None, ge=1, le=7)

    @field_validator("months")
    @classmethod
    def _months(cls, value: list[int] | None) -> list[int] | None:
        months = sorted(set(value)) if value else None
        return None if months is not None and len(months) == 12 else months

    @model_validator(mode="after")
    def _limits(self):
        if self.max_sessions is not None and self.max_sessions < self.min_sessions:
            raise ValueError("max_sessions is below min_sessions")
        return self


class ThresholdValues(BaseModel):
    """What the person knows about themself; everything may stay empty. Paces in seconds."""

    # Beats a minute at the threshold
    heart_rate: int | None = Field(default=None, ge=90, le=220)
    # Seconds a kilometre at the threshold
    run_pace: int | None = Field(default=None, ge=150, le=660)
    # Seconds per 100 m at the critical swim speed
    swim_pace: int | None = Field(default=None, ge=50, le=240)
    # FTP in watts
    power: int | None = Field(default=None, ge=50, le=600)


class ProfileWrite(BaseModel):
    hours_now: Hours
    hours_peak: Hours
    days: list[Weekday] = Field(min_length=1, max_length=7)
    long_day: Weekday
    means: list[MeansEntry] = Field(min_length=1, max_length=7)
    thresholds: ThresholdValues = ThresholdValues()

    @model_validator(mode="after")
    def _fits(self):
        self.days = sorted(set(self.days))
        if self.long_day not in self.days:
            raise ValueError("long_day is not one of the days")
        if self.hours_peak < self.hours_now:
            raise ValueError("hours_peak is below hours_now")
        modalities = [entry.modality for entry in self.means]
        if len(set(modalities)) != len(modalities):
            raise ValueError("a means is there twice")
        if set(modalities) == {"strength"}:
            raise ValueError("strength alone is no plan")
        return self


class ProfileRead(ProfileWrite):
    # Values too old to be used any more: "run_pace", "swim_pace", "power"
    stale: list[str]


class PlanSetup(BaseModel):
    goal: GoalRead | None
    profile: ProfileRead | None
    # What a goal can be, from the rule book: {"triathlon": ["sprint", …], …}
    sports: dict[str, list[str]]


class SessionRow(BaseModel):
    id: int
    day: date
    modality: str
    group: SportGroup
    kind: SessionKind
    minutes: int
    reps: int
    rep_minutes: int
    indoor: bool
    tags: list[str]
    state: SessionState
    moved: bool
    # What it was done with; null when ticked off by hand or not done
    activity: ActivityRow | None


class SeasonWeek(BaseModel):
    start: date
    phase: Phase
    recovery: bool
    minutes: int
    # The week of the goal
    race: bool
    # Its sessions are there
    made: bool


class SeasonRead(BaseModel):
    # Number of this week, from 1; null before the season or after it
    current: int | None
    weeks: list[SeasonWeek]


class WeekRead(BaseModel):
    start: date
    end: date
    # Number within the season, from 1; null when the goal was changed since
    number: int | None
    phase: Phase
    recovery: bool
    notes: list[str]
    sessions: list[SessionRow]
    minutes_planned: int
    minutes_done: int
    # Two hard days in a row, which the planner never makes: only moving can
    hard_in_a_row: bool


class PlanRead(BaseModel):
    today: date
    goal: GoalRead | None
    has_profile: bool
    season: SeasonRead | None
    start: date
    end: date
    week: WeekRead | None
    # Trained in this week without being planned
    extra: list[ActivityRow]
    # The week can be made (or made anew) now
    can_make: bool


class WeekMake(BaseModel):
    start: date


class SessionChange(BaseModel):
    """Another day of the same week, or what became of it ("planned" takes the word back)."""

    day: date | None = None
    state: Literal["planned", "skipped", "done"] | None = None


class StepRead(BaseModel):
    role: Literal["warmup", "steady", "work", "recovery", "cooldown"]
    seconds: int
    zone: Literal["low", "mid", "high"]
    # What to look at first, then the rest, in words of the asked language
    aims: list[str]


class BlockRead(BaseModel):
    repeat: int
    steps: list[StepRead]


class RuleSource(BaseModel):
    cite: str
    doi: str


class RuleRead(BaseModel):
    rule: str
    text: str
    evidence: str
    sources: list[RuleSource]


class DeviceRead(BaseModel):
    key: str
    label: str
    # Seen to work on a real device
    tested: bool


class SessionRead(SessionRow):
    week_start: date
    phase: Phase
    recovery: bool
    blocks: list[BlockRead]
    hints: list[str]
    why: list[RuleRead]
    # Where the numbers come from: own thresholds, Garmin's heart rate zones, or null when only the
    # impression counts
    aims_from: Literal["own", "garmin", "both"] | None
    # Makers that take a file for this session
    devices: list[DeviceRead]
