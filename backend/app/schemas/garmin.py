from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

# none: no key yet; expired: its date is over; refused: Garmin does not take it (any more)
GarminState = Literal["none", "ok", "expired", "refused"]


class GarminKeyWrite(BaseModel):
    """A new key with its date, or only another date for the key that is here."""

    key: Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=4000)] | None = None
    expires_on: date

    @model_validator(mode="after")
    def one_line(self) -> "GarminKeyWrite":
        if self.key is not None and not (self.key.isascii() and self.key.isprintable() and " " not in self.key):
            raise ValueError("the key is one line without spaces")
        return self


class GarminRead(BaseModel):
    state: GarminState
    hint: str | None = None
    expires_on: date | None = None
    # Days until the key ends; the interface warns when expires_soon is set
    days_left: int | None = None
    expires_soon: bool = False
    last_sync_at: datetime | None = Field(default=None, description="UTC")
    # A code (garmin_unavailable, garmin_limited …) as long as the last attempt failed
    error: str | None = None
    # A sync is asked for or running; importing: everything older is still coming in
    busy: bool = False
    importing: bool = False
    activities: int = 0
    first_day: date | None = None
