from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class TokenCreate(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    # One of them: a key reads the training days, or it opens the calendar feed
    scopes: list[Literal["read", "calendar"]] = Field(min_length=1, max_length=1)
    # 30, 90 or 365 days; left out: until revoked
    expires_in_days: Literal[30, 90, 365] | None = None


class TokenRead(BaseModel):
    id: int
    label: str
    scopes: list[str]
    created_at: datetime
    last_used_at: datetime | None
    expires_at: datetime | None
    revoked_at: datetime | None


class TokenCreated(TokenRead):
    # Shown once; only its hash is stored
    token: str
