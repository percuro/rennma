from datetime import UTC, date, datetime, time

from fastapi import Depends

from app.config import get_default_timezone_name, get_zone


class Clock:
    """Current time; replaceable in tests via dependency_overrides[get_clock]."""

    def now(self) -> datetime:
        return datetime.now(UTC)

    def _local(self) -> datetime:
        return self.now().astimezone(get_zone(get_default_timezone_name()))

    def today(self) -> date:
        """Today in the instance's time zone (DEFAULT_TIMEZONE), never the server clock's date."""
        return self._local().date()

    def time_of_day(self) -> time:
        """The time on the instance's clock (DEFAULT_TIMEZONE)."""
        return self._local().time()

    def hour(self) -> int:
        return self.time_of_day().hour


class FixedClock(Clock):
    def __init__(self, day: date, hour: int = 12, minute: int = 0):
        self.day = day
        self.at = time(hour, minute)

    def now(self) -> datetime:
        return datetime.combine(self.day, self.at, tzinfo=UTC)

    def today(self) -> date:
        return self.day

    def time_of_day(self) -> time:
        return self.at


def get_clock() -> Clock:
    return Clock()


def get_today(clock: Clock = Depends(get_clock)) -> date:
    """Today in the instance's default time zone."""
    return clock.today()
