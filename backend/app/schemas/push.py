from datetime import datetime, time

from pydantic import BaseModel, Field, field_validator

from app.services.day_settings import EVENING_RANGE, MORNING_RANGE


class PushConfigRead(BaseModel):
    enabled: bool
    # applicationServerKey for PushManager.subscribe (base64url); None when push is off
    public_key: str | None


class PushKeys(BaseModel):
    p256dh: str = Field(max_length=100)
    auth: str = Field(max_length=40)


class PushSubscriptionCreate(BaseModel):
    """What PushSubscription.toJSON() returns in the browser, plus the endpoint it replaces."""

    endpoint: str = Field(max_length=1000)
    keys: PushKeys
    # Set by the service worker after "pushsubscriptionchange": the old subscription is replaced
    old_endpoint: str | None = Field(default=None, max_length=1000)
    # Which of the two this device gets; left out: as it was, both for a new device
    morning: bool | None = None
    evening: bool | None = None
    # Only renew what this person already has here (by either endpoint). Signed out from another device,
    # a browser keeps its subscription: that alone must not turn the notifications on again
    refresh: bool = False


class PushDeviceRead(BaseModel):
    id: int
    device: str | None
    morning: bool
    evening: bool
    created_at: datetime
    last_success_at: datetime | None
    last_error: str | None
    # Registered from the session making this request
    current: bool


class DayTimes(BaseModel):
    """On the clock of the instance: the morning comes with the night, at the latest at
    morning_latest; the evening at evening_at."""

    morning_latest: time
    evening_at: time


class DayTimesWrite(DayTimes):
    @field_validator("morning_latest", "evening_at")
    @classmethod
    def minutes_only(cls, value: time) -> time:
        if value.tzinfo is not None or value.second or value.microsecond:
            raise ValueError("a time without seconds and without a zone")
        return value

    @field_validator("morning_latest")
    @classmethod
    def morning(cls, value: time) -> time:
        return _within(value, MORNING_RANGE)

    @field_validator("evening_at")
    @classmethod
    def evening(cls, value: time) -> time:
        return _within(value, EVENING_RANGE)


def _within(value: time, limits: tuple[time, time]) -> time:
    first, last = limits
    if not first <= value <= last:
        raise ValueError(f"between {first:%H:%M} and {last:%H:%M}")
    return value
