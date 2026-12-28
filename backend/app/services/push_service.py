"""Devices that get the notifications of the morning and the evening: subscribe, list, remove, test."""

import json
from datetime import datetime

from fastapi import Request, status
from sqlalchemy.orm import Session

from app.config import get_push_contact, push_enabled
from app.errors import AppError
from app.models.push import SUBSCRIPTIONS_MAX, PushSubscription
from app.models.user import User
from app.repositories.push_repository import PushRepository
from app.schemas.push import DayTimes, DayTimesWrite, PushConfigRead, PushDeviceRead, PushSubscriptionCreate
from app.services import day_settings, security_log
from app.services.client_address import client_ip
from app.services.devices import describe_user_agent
from app.services.login_rate_limiter import LoginRateLimiter
from app.services.mail_texts import pick_locale
from app.services.push_texts import TEST, payload_of
from app.services.webpush.endpoints import decode_keys, endpoint_allowed
from app.services.webpush.keys import ensure_vapid_keys
from app.services.webpush.sender import PushSender, SendResult
from app.services.webpush.vapid import Vapid

# Test notifications: 5 per account in 10 minutes
test_rate_limiter = LoginRateLimiter("push_test", window_seconds=10 * 60)


def require_push_enabled() -> None:
    if not push_enabled():
        raise AppError(status.HTTP_404_NOT_FOUND, "push_disabled", "Notifications are turned off on this server")


def make_sender(db: Session) -> PushSender:
    return PushSender(Vapid(ensure_vapid_keys(db), get_push_contact()))


def record_result(subscription: PushSubscription, result: SendResult, now: datetime) -> None:
    """Remember how the last push went; the caller deletes the subscription if it is gone."""
    if result.outcome == "ok":
        subscription.last_success_at = now
        subscription.last_error = None
    elif result.outcome == "failed":
        subscription.last_error = (result.reason or "failed")[:200]


def device_read(subscription: PushSubscription, current_session_id: int | None) -> PushDeviceRead:
    return PushDeviceRead(
        id=subscription.id,
        device=describe_user_agent(subscription.user_agent),
        morning=subscription.morning,
        evening=subscription.evening,
        created_at=subscription.created_at,
        last_success_at=subscription.last_success_at,
        last_error=subscription.last_error,
        current=current_session_id is not None and subscription.session_id == current_session_id,
    )


class PushService:
    def __init__(self, db: Session, user: User, session_id: int | None):
        self.db = db
        self.user = user
        self.session_id = session_id
        self.repository = PushRepository(db)

    def config(self) -> PushConfigRead:
        if not push_enabled():
            return PushConfigRead(enabled=False, public_key=None)
        return PushConfigRead(enabled=True, public_key=ensure_vapid_keys(self.db).public_key)

    # --- When -----------------------------------------------------------------

    def times(self) -> DayTimes:
        settings = day_settings.find(self.db, self.user.id)
        return DayTimes(
            morning_latest=day_settings.morning_latest(settings), evening_at=day_settings.evening_at(settings)
        )

    def set_times(self, data: DayTimesWrite) -> DayTimes:
        settings = day_settings.find_or_add(self.db, self.user.id)
        settings.morning_latest, settings.evening_at = data.morning_latest, data.evening_at
        self.db.commit()
        return self.times()

    # --- Where ----------------------------------------------------------------

    def devices(self) -> list[PushDeviceRead]:
        return [device_read(s, self.session_id) for s in self.repository.list_for_user(self.user.id)]

    def subscribe(self, data: PushSubscriptionCreate, request: Request) -> tuple[PushDeviceRead, bool]:
        """Create or refresh the subscription for this endpoint. Returns (device, created)."""
        if not endpoint_allowed(data.endpoint):
            raise AppError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "push_endpoint_not_allowed",
                "This push service is not allowed on this server",
            )
        try:
            decode_keys(data.keys.p256dh, data.keys.auth)
        except ValueError as error:
            raise AppError(
                status.HTTP_422_UNPROCESSABLE_CONTENT, "push_invalid_keys", "The subscription keys are invalid"
            ) from error
        subscription = self.repository.get_by_endpoint(data.endpoint)
        created = subscription is None or subscription.user_id != self.user.id
        before = None if created else subscription
        if data.old_endpoint and data.old_endpoint != data.endpoint:
            replaced = self.repository.get_by_endpoint(data.old_endpoint)
            if replaced is not None and replaced.user_id == self.user.id:
                before = before or replaced
                self.db.delete(replaced)
                self.db.flush()
        if created and self.repository.count_for_user(self.user.id) >= SUBSCRIPTIONS_MAX:
            raise AppError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "push_too_many_devices",
                f"At most {SUBSCRIPTIONS_MAX} devices can get notifications",
                most=SUBSCRIPTIONS_MAX,
            )
        morning, evening = (before.morning, before.evening) if before is not None else (True, True)
        if subscription is None:
            subscription = PushSubscription(endpoint=data.endpoint)
            self.db.add(subscription)
        # Same browser, other account (someone logged in as another person): it moves over
        subscription.user_id = self.user.id
        subscription.session_id = self.session_id
        subscription.p256dh = data.keys.p256dh
        subscription.auth = data.keys.auth
        subscription.user_agent = request.headers.get("User-Agent", "")[:200] or None
        subscription.locale = pick_locale(request=request)
        subscription.morning = morning if data.morning is None else data.morning
        subscription.evening = evening if data.evening is None else data.evening
        subscription.last_error = None
        if created:
            security_log.record(self.db, "push.device_added", actor=self.user, target=self.user, commit=False)
        self.db.commit()
        return device_read(subscription, self.session_id), created

    def change(self, subscription_id: int, morning: bool, evening: bool) -> PushDeviceRead:
        subscription = self._get(subscription_id)
        subscription.morning, subscription.evening = morning, evening
        self.db.commit()
        return device_read(subscription, self.session_id)

    def remove(self, subscription_id: int) -> None:
        subscription = self._get(subscription_id)
        security_log.record(self.db, "push.device_removed", actor=self.user, target=self.user, commit=False)
        self.db.delete(subscription)
        self.db.commit()

    def send_test(self, subscription_id: int, request: Request, sender: PushSender, now: datetime) -> None:
        subscription = self._get(subscription_id)
        test_rate_limiter.check(str(self.user.id), client_ip(request))
        test_rate_limiter.record_failure(str(self.user.id), client_ip(request))
        payload = payload_of(TEST, pick_locale(self.user.locale, subscription.locale))
        result = sender.send(
            subscription.endpoint,
            subscription.p256dh,
            subscription.auth,
            json.dumps(payload, ensure_ascii=False).encode(),
            ttl=600,
        )
        if result.outcome == "gone":
            self.db.delete(subscription)
            self.db.commit()
            raise AppError(
                status.HTTP_410_GONE, "push_gone", "This device no longer accepts notifications; it was removed"
            )
        record_result(subscription, result, now)
        self.db.commit()
        if result.outcome == "failed":
            raise AppError(
                status.HTTP_502_BAD_GATEWAY, "push_send_failed", "The push service did not accept the notification"
            )

    def _get(self, subscription_id: int) -> PushSubscription:
        subscription = self.repository.get_for_user(subscription_id, self.user.id)
        if subscription is None:
            raise AppError(status.HTTP_404_NOT_FOUND, "push_not_found", "Device not found")
        return subscription
