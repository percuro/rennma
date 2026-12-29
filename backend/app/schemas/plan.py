"""The training plan as the web app reads and changes it (internal, app/api/contract.py)."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.activities import ActivityRow, SportGroup

# What can be planned; "other" of the rule book has no plan
MeansModality = Literal["run", "trail", "bike", "swim", "xc_classic", "xc_skate", "strength"]
SessionKind = Literal["easy", "long", "threshold", "intervals", "strength", "race"]
Phase = Literal["general", "build", "specific", "taper"]
Focus = Literal["base", "threshold", "vo2max", "maintain", "return"]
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


class FocusWrite(BaseModel):
    """Some weeks without a race to aim at. weeks: null = until further notice."""

    sport: str = Field(max_length=32)
    focus: Focus
    weeks: int | None = Field(ge=1, le=52)
    start: Literal["this_week", "next_week"] = "this_week"


class FocusRead(BaseModel):
    sport: str
    focus: Focus
    weeks: int
    # Until further notice: the next one follows by itself
    renews: bool
    # Monday of the first and Sunday of the last week
    start: date
    end: date
    # Why the app chose this focus, as a code with its numbers; null = the person did
    reason: str | None
    numbers: dict[str, int]


class FocusSuggestion(BaseModel):
    """What the last weeks speak for. reason: a code ("after_race") with the numbers it rests on."""

    sport: str
    focus: Focus
    weeks: int
    reason: str
    numbers: dict[str, int]
    # The Monday it would begin on
    start: date


class RaceWrite(BaseModel):
    """A race on the way. minutes: how long it will probably take; null = as usual for the distance."""

    sport: str = Field(max_length=32)
    format: str = Field(max_length=32)
    day: date
    name: str = Field(default="", max_length=80)
    minutes: int | None = Field(default=None, ge=5, le=1440)


class RaceRead(RaceWrite):
    id: int
    # What the plan counts with: the person's own time or the usual one
    expected: int
    days_left: int


class RuleSource(BaseModel):
    cite: str
    doi: str


class RuleRead(BaseModel):
    rule: str
    text: str
    evidence: str
    sources: list[RuleSource]


class FocusChoice(BaseModel):
    focus: Focus
    # How long the app would make it
    weeks: int
    # What is known about it
    why: RuleRead


class PlanSetup(BaseModel):
    goal: GoalRead | None
    # The weeks without a race: the running ones, else the ones that begin next
    block: FocusRead | None
    races: list[RaceRead]
    profile: ProfileRead | None
    # What a goal can be, from the rule book: {"triathlon": ["sprint", …], …}
    sports: dict[str, list[str]]
    # The usual minutes of every one of them
    race_minutes: dict[str, dict[str, int]]
    focuses: list[FocusChoice]
    # How long a block can be, and after how many weeks one without an end renews itself
    block_weeks: list[int]
    renew_weeks: int
    suggestion: FocusSuggestion
    # Endurance hours a week lately, from the activities; null = nothing known
    hours_lately: float | None


class AdaptationRead(BaseModel):
    """What the balance of a day made of a session, and what it was before. Never why."""

    action: Literal["easier", "moved", "replaced", "skipped", "kept"]
    modality: str
    kind: SessionKind
    minutes: int
    day: date
    can_undo: bool


class SessionRow(BaseModel):
    id: int
    day: date
    modality: str
    group: SportGroup
    kind: SessionKind
    # Of a race
    name: str | None
    minutes: int
    reps: int
    rep_minutes: int
    indoor: bool
    tags: list[str]
    state: SessionState
    moved: bool
    adaptation: AdaptationRead | None = None
    # What it was done with; null when ticked off by hand or not done
    activity: ActivityRow | None


class SeasonWeek(BaseModel):
    start: date
    phase: Phase
    recovery: bool
    minutes: int
    # What a week without a race to aim at works on
    focus: Focus | None
    # The week of the goal
    race: bool
    # A race on the way lies in it
    side_race: bool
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
    focus: Focus | None
    recovery: bool
    notes: list[str]
    sessions: list[SessionRow]
    minutes_planned: int
    minutes_done: int
    # Two hard days in a row, which the planner never makes: only moving can
    hard_in_a_row: bool


class PauseRead(BaseModel):
    """Some time without any training, to be asked about once: go on, or start anew."""

    # Full days without training
    days: int
    # The last day of training before them
    last: date
    # There was training again since
    over: bool
    # The running week was made smaller because of it
    lighter: bool
    # Endurance hours a week a new start begins with
    hours: float


class PauseAnswer(BaseModel):
    """last: of the break that was shown. restart: the weeks are counted from this one on; else the plan goes on."""

    last: date
    restart: bool


class MissedRead(BaseModel):
    """Yesterday's session, if it stayed undone. move_to: a day of the same week it fits on; null = none does."""

    session: SessionRow
    move_to: date | None


class PlanRead(BaseModel):
    today: date
    goal: GoalRead | None
    block: FocusRead | None
    next_block: FocusRead | None
    # From today on
    races: list[RaceRead]
    # When nothing is planned after this week
    suggestion: FocusSuggestion | None
    has_profile: bool
    # What stayed undone lately; at most one of them is asked about
    pause: PauseRead | None
    missed: MissedRead | None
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


class DeviceRead(BaseModel):
    key: str
    label: str
    # Seen to work on a real device
    tested: bool


class SessionRead(SessionRow):
    week_start: date
    phase: Phase
    focus: Focus | None
    recovery: bool
    blocks: list[BlockRead]
    hints: list[str]
    why: list[RuleRead]
    # Where the numbers come from: own thresholds, Garmin's heart rate zones, or null when only the
    # impression counts
    aims_from: Literal["own", "garmin", "both"] | None
    # Makers that take a file for this session
    devices: list[DeviceRead]
