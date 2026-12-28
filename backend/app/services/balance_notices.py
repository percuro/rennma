"""The background job of the notifications: the morning balance as soon as the night is there, the
evening balance at its time, to every device that wants them.

- The morning looks from MORNING_FROM on. Without a night (no watch in bed, Garmin silent) it comes at
  the person's latest time; who already said how they feel does not need it any more.
- After a short interruption a notification is caught up, after GRACE it is dropped.
- That it was sent is stored before it is sent: none at all is better than the same one twice.
"""

import json
import logging
import time as ticking
from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.dependencies.clock import Clock
from app.config import push_enabled
from app.models.daily import DailyValues
from app.models.push import PushSubscription
from app.models.user import User
from app.services import day_settings
from app.services.mail_texts import pick_locale
from app.services.push_service import make_sender, record_result
from app.services.push_texts import EVENING, MORNING, payload_of
from app.services.webpush.sender import PushSender

# The loop comes by every few seconds; a minute is exact enough
PAUSE_SECONDS = 60
GRACE = timedelta(minutes=15)
# How long a push service keeps it for a phone that is off
TTL_SECONDS = {MORNING: 3 * 3600, EVENING: 2 * 3600}

logger = logging.getLogger(__name__)


def _with_grace(at: time) -> time:
    """day_settings.EVENING_RANGE ends early enough that this stays on the same day."""
    return (datetime.combine(date.min, at) + GRACE).time()


def morning_is_due(at: time, latest: time, night_is_there: bool) -> bool:
    if not day_settings.MORNING_FROM <= at < _with_grace(latest):
        return False
    return night_is_there or at >= latest


def evening_is_due(at: time, evening: time) -> bool:
    return evening <= at < _with_grace(evening)


def _said_how_it_is(db: Session, user_id: int, today: date) -> bool:
    row = db.scalar(select(DailyValues).where(DailyValues.user_id == user_id, DailyValues.day == today))
    return row is not None and (row.feeling is not None or row.feeling_skipped)


class BalanceNotices:
    def __init__(
        self,
        session_factory: Callable[[], Session],
        clock: Clock,
        ticks: Callable[[], float] = ticking.monotonic,
        sender_of: Callable[[Session], PushSender] = make_sender,
    ):
        self._session_factory = session_factory
        self._clock = clock
        self._ticks = ticks
        self._sender_of = sender_of
        self._next: float | None = None

    def run_due(self) -> int:
        """Send what is due; returns how many notifications arrived at a push service."""
        if self._next is not None and self._ticks() < self._next:
            return 0
        self._next = self._ticks() + PAUSE_SECONDS
        if not push_enabled():
            return 0
        with self._session_factory() as db:
            due = [(user, kind) for user in self._people(db) for kind in self._due(db, user)]
            if not due:
                return 0
            sender = self._sender_of(db)
            try:
                return sum(self._send(db, sender, user, kind) for user, kind in due)
            finally:
                sender.close()

    def _people(self, db: Session) -> list[User]:
        with_device = select(PushSubscription.user_id).where(or_(PushSubscription.morning, PushSubscription.evening))
        return list(db.scalars(select(User).where(User.is_active, User.id.in_(with_device)).order_by(User.id)))

    def _due(self, db: Session, user: User) -> list[str]:
        """What to send now; stored as sent."""
        today, at = self._clock.today(), self._clock.time_of_day()
        settings = day_settings.find(db, user.id)
        morning_sent = settings.morning_sent_on if settings is not None else None
        evening_sent = settings.evening_sent_on if settings is not None else None
        due = []
        if (
            morning_sent != today
            and morning_is_due(
                at, day_settings.morning_latest(settings), day_settings.night_is_there(db, user.id, today)
            )
            and not _said_how_it_is(db, user.id, today)
        ):
            due.append(MORNING)
        if evening_sent != today and evening_is_due(at, day_settings.evening_at(settings)):
            due.append(EVENING)
        if due:
            settings = day_settings.find_or_add(db, user.id)
            if MORNING in due:
                settings.morning_sent_on = today
            if EVENING in due:
                settings.evening_sent_on = today
            db.commit()
        return due

    def _send(self, db: Session, sender: PushSender, user: User, kind: str) -> int:
        wanted = PushSubscription.morning if kind == MORNING else PushSubscription.evening
        subscriptions = db.scalars(select(PushSubscription).where(PushSubscription.user_id == user.id, wanted)).all()
        now = self._clock.now().astimezone(UTC).replace(tzinfo=None)
        sent = 0
        for subscription in subscriptions:
            payload = payload_of(kind, pick_locale(user.locale, subscription.locale))
            result = sender.send(
                subscription.endpoint,
                subscription.p256dh,
                subscription.auth,
                json.dumps(payload, ensure_ascii=False).encode(),
                ttl=TTL_SECONDS[kind],
                topic="balance",
            )
            if result.outcome == "gone":
                db.delete(subscription)
            else:
                record_result(subscription, result, now)
                sent += result.outcome == "ok"
        db.commit()
        return sent
