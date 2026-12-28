"""The balance of a day, morning and evening (internal): what was measured, what it means, what is asked."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.activities import ActivityRow, SportGroup
from app.schemas.entries import BodyPart, EntryRead, Severity
from app.schemas.plan import RuleRead, SessionRow
from app.schemas.recovery import ReadinessRead

Topic = Literal["everyday", "recovery", "habit"]
Measure = Literal["steps", "floors", "sleep"]


class SessionAdvice(BaseModel):
    """A planned session, what the rule book suggests for it, and what can be tapped."""

    session: SessionRow
    action: Literal["keep", "easier", "replace", "rest"]
    # easier, replace: how long the easy one is, and in which sport
    minutes: int | None = None
    modality: str | None = None
    # Why, as codes ("hrv_low_feeling_good")
    notes: list[str]
    # Empty: nothing to decide
    options: list[Literal["easier", "move", "replace", "skip", "keep"]]
    # move: the day it would change places with
    move_to: date | None = None
    why: list[RuleRead]


class ActionWrite(BaseModel):
    action: Literal["easier", "move", "replace", "skip", "keep"]


class NightRead(BaseModel):
    """null = Garmin has no value, or there are too few nights to say what is usual."""

    sleep_seconds: int | None
    sleep_score: int | None
    usual_sleep: int | None
    sleep_short: bool
    hrv: int | None
    # The last week against the own range: that is what counts
    hrv_week: float | None
    hrv_low: float | None
    hrv_high: float | None
    resting_heart_rate: int | None
    usual_heart_rate: int | None
    heart_rate_high: bool
    # The highest Body Battery of the day so far; shown only
    battery: int | None
    # by_half: compared with nights of the same half of the cycle. doubtful: what stands out may come from it
    cycle: Literal["by_half", "doubtful"] | None


class AdviceRead(BaseModel):
    """How intense today may be, for a day without a plan."""

    level: Literal["rest", "easy", "steady", "hard"]
    minutes_from: int | None
    minutes_to: int | None
    # What the duration and the heart rate are for
    modality: str | None
    group: SportGroup | None
    heart_rate_from: int | None
    heart_rate_to: int | None
    effort_from: int | None
    effort_to: int | None
    # Filled only if an injury leaves some of them out
    sports: list[str]
    notes: list[str]
    why: list[RuleRead]


class MorningRead(BaseModel):
    # First comes the own impression; until it is given or skipped, the night stays closed
    asks_feeling: bool
    feeling: int | None
    # Garmin does not have the night yet, and it may still come
    waiting: bool
    night: NightRead | None
    readiness: ReadinessRead
    has_plan: bool
    sessions: list[SessionAdvice]
    # Later sessions of this week that an injury concerns
    later: list[SessionAdvice]
    # Only without a plan for this week
    advice: AdviceRead | None
    # What the readiness rests on
    why: list[RuleRead]


class Amount(BaseModel):
    """Against the person's own mean of the last four weeks; null = too few days."""

    value: int | None
    usual: int | None


class BedtimeRead(BaseModel):
    # Clock times, "22:30"
    at: str
    wake: str
    sleep_minutes: int


class EveningRead(BaseModel):
    activities: list[ActivityRow]
    minutes_done: int
    # null without a plan
    minutes_planned: int | None
    steps: Amount
    floors: Amount
    stress: Amount
    battery_last: int | None
    battery_charged: int | None
    battery_drained: int | None
    # Whether there is a plan for tomorrow; without sessions it is a day off
    tomorrow_planned: bool
    tomorrow: list[SessionRow]
    bedtime: BedtimeRead | None
    # Training ended less than four hours before the usual time to fall asleep
    late: bool
    why: list[RuleRead]


class AskRead(BaseModel):
    """The one question that is put now."""

    kind: Literal["still_ill", "injury_changed", "pain", "block_sport", "replan", "exertion"]
    entry_id: int | None = None
    modality: str | None = None
    activity: ActivityRow | None = None


class SportNow(BaseModel):
    modality: str
    level: Literal["no", "easy"]
    # The way back: until when, and whether the sessions are short for now
    returning: bool
    short: bool
    until: date | None


class HealthNow(BaseModel):
    """What holds today; empty for somebody who is well."""

    ill: Severity | None
    ill_days: int
    # After an illness: the last easy day
    easy_until: date | None
    sports: list[SportNow]
    body_parts: list[BodyPart]
    # What runs, to be opened from here
    running: list[EntryRead]
    # It has gone on for long: time for a doctor
    see_doctor: bool
    cycle: bool
    # The one that begins next; the running one is with what runs
    next_vacation: EntryRead | None = None


class ChallengeRead(BaseModel):
    key: str
    text: str
    topic: Topic
    # What Garmin checks; null = ticked or counted by hand
    measure: Measure | None
    # Without a measure: how often on the day, and how often so far; null = once, to be ticked
    target: int | None
    value: int | None
    # null = not to be said yet: the night is still ahead, or Garmin has no value
    done: bool | None


class ChallengeToday(BaseModel):
    # Until something is chosen: up to three
    offers: list[ChallengeRead]
    chosen: ChallengeRead | None
    # "None today" was the answer
    declined: bool
    # Of yesterday, if last night decided about it
    yesterday: ChallengeRead | None


class BalanceRead(BaseModel):
    today: date
    part: Literal["morning", "evening"]
    ask: AskRead | None
    health: HealthNow
    morning: MorningRead
    # From the evening on
    evening: EveningRead | None
    challenge: ChallengeToday


class ReplanWrite(BaseModel):
    replan: bool


class ChallengeChoice(BaseModel):
    # null = none today
    key: str | None = Field(max_length=40)


class ChallengeDone(BaseModel):
    done: bool


class ChallengeCount(BaseModel):
    count: int = Field(ge=0, le=20)


class ReadyChallenge(BaseModel):
    key: str
    text: str
    topic: Topic
    measured: bool
    times: int
    on: bool


class ChallengeOn(BaseModel):
    on: bool


class OwnChallengeRead(BaseModel):
    id: int
    text: str
    topic: Topic
    times: int


class OwnChallengeWrite(BaseModel):
    text: str = Field(min_length=1, max_length=120)
    topic: Topic
    # How often on the day
    times: int = Field(default=1, ge=1, le=20)


class ChallengesRead(BaseModel):
    ready: list[ReadyChallenge]
    own: list[OwnChallengeRead]
