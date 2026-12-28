"""What a person enters about their health: illness, injury, period (internal; nobody else sees any of it)."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.schemas.plan import MeansModality

EntryKind = Literal["illness", "injury", "period"]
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


EntryWrite = Annotated[IllnessWrite | InjuryWrite | PeriodWrite, Field(discriminator="kind")]


class EntryRead(BaseModel):
    id: int
    kind: EntryKind
    start: date
    # Illness and injury: the first day without it. Null while it lasts
    well_on: date | None
    # Period: its last day
    end: date | None
    running: bool
    # Up to today, or as long as it lasted
    days: int
    severity: Severity | None
    body_part: BodyPart | None
    sports: list[SportLimitEntry]


class HealthRead(BaseModel):
    # Whether the period is to be seen at all
    cycle: bool
    # What lasts comes first, then the latest
    entries: list[EntryRead]
    # The sports an injury can be entered for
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
