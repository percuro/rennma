"""A week looked back on: what was planned against what was done (internal)."""

from datetime import date
from typing import Literal

from pydantic import BaseModel

from app.schemas.activities import SportGroup

Verdict = Literal["no_plan", "running", "as_planned", "more", "less"]


class ZoneMinutes(BaseModel):
    """Easy, middling and hard minutes, without strength."""

    low: int
    mid: int
    high: int


class PlannedWeek(BaseModel):
    """Everything the plan had for the week, what was left out as well."""

    sessions: int
    # Threshold, intervals and races
    hard: int
    minutes: int
    # Of the days that are over, for a week that is still running
    minutes_so_far: int
    zones: ZoneMinutes


class DoneWeek(BaseModel):
    activities: int
    minutes: int
    # Garmin's; null = trained, but Garmin has none
    load: int | None
    # Of the planned ones; null without a plan
    sessions: int | None
    hard: int | None
    skipped: int | None
    # Activities no session was planned for
    extra: int | None
    # null = no activity with times in the heart rate zones
    zones: ZoneMinutes | None
    # How many minutes of the week the zones speak for
    zones_minutes: int


class ReviewGroup(BaseModel):
    group: SportGroup
    planned: int
    done: int


class ReviewWeek(BaseModel):
    start: date
    # null without a plan
    planned: int | None
    done: int


class ReviewRead(BaseModel):
    today: date
    start: date
    end: date
    planned: PlannedWeek | None
    done: DoneWeek
    groups: list[ReviewGroup]
    verdict: Verdict
    # "hard_missed", "harder_than_planned"
    notes: list[str]
    # Eight weeks up to this one, the oldest first
    weeks: list[ReviewWeek]
    # Whether there is anything before this week
    earlier: bool
