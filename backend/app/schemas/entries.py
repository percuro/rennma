"""What a person enters about themselves: illness, injury, period, vacation (internal; nobody else sees any of it)."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.schemas.plan import MeansModality

EntryKind = Literal["illness", "injury", "period", "vacation"]
Severity = Literal["mild", "severe"]
# How much of a sport an injury leaves
SportLevel = Literal["no", "easy", "free"]
BodyPart = Literal[
    "foot",
    "ankle",
    "achilles",
    "lower_leg",
    "knee",
    "thigh",
    "hip",
    "back",
    "neck",
    "shoulder",
    "arm",
    "hand",
    "other",
]
Pain = Literal["none", "some", "clear"]


class SportLimitEntry(BaseModel):
    modality: MeansModality
    level: SportLevel


class IllnessWrite(BaseModel):
    kind: Literal["illness"]
    start: date
    # The first day without it; null while it lasts
    well_on: date | None = None
    severity: Severity


class InjuryWrite(BaseModel):
    kind: Literal["injury"]
    start: date
    well_on: date | None = None
    body_part: BodyPart | None = None
    # What is not named is as before
    sports: list[SportLimitEntry] = Field(min_length=1, max_length=7)


class PeriodWrite(BaseModel):
    kind: Literal["period"]
    start: date
    # Its last day; may stay open for good
    end: date | None = None


class VacationWrite(BaseModel):
    kind: Literal["vacation"]
    start: date
    # Its last day; both may lie ahead, and it ends by itself
    end: date
    # What can be done there; empty: training pauses
    possible: list[MeansModality] = Field(default=[], max_length=7)


EntryWrite = Annotated[IllnessWrite | InjuryWrite | PeriodWrite | VacationWrite, Field(discriminator="kind")]


class EntryRead(BaseModel):
    id: int
    kind: EntryKind
    start: date
    # Illness and injury: the first day without it. Null while it lasts
    well_on: date | None
    # Period and vacation: the last day
    end: date | None
    running: bool
    # Up to today, or as long as it lasted; of a vacation all of them
    days: int
    severity: Severity | None
    body_part: BodyPart | None
    sports: list[SportLimitEntry]
    # Vacation: what can be done there
    possible: list[MeansModality] = []


class HealthRead(BaseModel):
    # Whether the period is to be seen at all
    cycle: bool
    # What lasts comes first, then the latest
    entries: list[EntryRead]
    # The sports an injury or a vacation can be entered for
    sports: list[MeansModality]
    # Entries that cannot be read any more, because the server's key changed
    unreadable: int


class CycleWrite(BaseModel):
    on: bool


class PainWrite(BaseModel):
    modality: MeansModality
    pain: Pain


class BlockWrite(BaseModel):
    """After clear pain: true = this sport is out of the question again, false = it stays as it is."""

    modality: MeansModality
    block: bool
