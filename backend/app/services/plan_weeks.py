"""The background job of the plan: on Sunday evening the next week, and a week that is missing."""

import time
from collections.abc import Callable
from datetime import UTC

from sqlalchemy.orm import Session

from app.api.dependencies.clock import Clock
from app.services import plan_service

# The loop comes by every few seconds; a week does not need that
PAUSE_SECONDS = 60


class PlanWeeks:
    def __init__(
        self, session_factory: Callable[[], Session], clock: Clock, ticks: Callable[[], float] = time.monotonic
    ):
        self._session_factory = session_factory
        self._clock = clock
        self._ticks = ticks
        self._next: float | None = None

    def run_due(self) -> int:
        """Make what is due; returns how many weeks."""
        if self._next is not None and self._ticks() < self._next:
            return 0
        self._next = self._ticks() + PAUSE_SECONDS
        now = self._clock.now().astimezone(UTC).replace(tzinfo=None)
        with self._session_factory() as db:
            return plan_service.make_due_weeks(db, self._clock.today(), self._clock.hour(), now)
