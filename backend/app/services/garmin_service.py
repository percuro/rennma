"""A person's Garmin connection as they see it: enter the key, see the state, ask for a sync."""

from datetime import date, timedelta

import httpx
from fastapi import Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models.activity import Activity
from app.models.garmin import GarminLink
from app.models.user import User
from app.schemas.garmin import GarminKeyWrite, GarminRead
from app.services import secret_box, security_log
from app.services.client_address import client_ip
from app.services.garmin_client import GarminClient, GarminError, KeyRefused, utcnow
from app.services.login_rate_limiter import LoginRateLimiter

WARN_DAYS = 14
REQUEST_PAUSE = timedelta(seconds=10)
# Garmin gives keys for a year at most; a later date is a slip of the pen
MAX_KEY_DAYS = 366

# Every key that is refused asks Garmin once; wrong ones must not become a flood from here
key_rate_limiter = LoginRateLimiter("garmin", account_limit=5, ip_limit=20)


class GarminService:
    def __init__(self, db: Session, today: date, transport: httpx.BaseTransport | None = None):
        self.db = db
        self.today = today
        self.transport = transport

    def _link(self, user: User) -> GarminLink | None:
        return self.db.scalar(select(GarminLink).where(GarminLink.user_id == user.id))

    def _connected(self, user: User) -> GarminLink:
        link = self._link(user)
        if link is None:
            raise AppError(status.HTTP_409_CONFLICT, "garmin_not_connected", "No Garmin key has been entered")
        return link

    def read(self, user: User) -> GarminRead:
        count, first_day = self.db.execute(
            select(func.count(), func.min(Activity.day)).where(Activity.user_id == user.id)
        ).one()
        link = self._link(user)
        if link is None:
            return GarminRead(state="none", activities=count, first_day=first_day)
        days_left = (link.expires_on - self.today).days
        state = "refused" if link.refused else "expired" if days_left < 0 else "ok"
        importing = state == "ok" and not link.backfill_done
        return GarminRead(
            state=state,
            hint=link.hint,
            expires_on=link.expires_on,
            days_left=days_left,
            expires_soon=state == "ok" and days_left <= WARN_DAYS,
            last_sync_at=link.last_sync_at,
            error=link.last_error,
            # After a failure nothing is under way until the next attempt
            busy=state == "ok" and (link.asked or link.unfinished or (importing and link.last_error is None)),
            importing=importing,
            activities=count,
            first_day=first_day,
        )

    def set_key(self, user: User, data: GarminKeyWrite, request: Request) -> GarminRead:
        """Store a key once Garmin has taken it, or correct the date of the one that is here."""
        if not self.today <= data.expires_on <= self.today + timedelta(days=MAX_KEY_DAYS):
            raise AppError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "garmin_expiry_out_of_range",
                "A key ends between today and a year from now",
            )
        if data.key is None:
            self._connected(user).expires_on = data.expires_on
            self.db.commit()
            return self.read(user)
        ip_address = client_ip(request)
        key_rate_limiter.check(user.username, ip_address)
        with GarminClient(data.key, transport=self.transport) as client:
            try:
                client.renew_token()
            except KeyRefused as exc:
                key_rate_limiter.record_failure(user.username, ip_address)
                raise AppError(
                    status.HTTP_422_UNPROCESSABLE_CONTENT, exc.code, "Garmin does not take this key"
                ) from exc
            except GarminError as exc:
                raise AppError(status.HTTP_502_BAD_GATEWAY, exc.code, "Garmin does not answer as expected") from exc
            token, expires_at = client.token, client.token_expires_at
        key_rate_limiter.record_success(user.username)
        link = self._link(user)
        if link is None:
            link = GarminLink(user_id=user.id)
            self.db.add(link)
        link.secret = secret_box.seal(data.key)
        link.hint = secret_box.hint(data.key)
        link.expires_on = data.expires_on
        link.token, link.token_expires_at = secret_box.seal(token or ""), expires_at
        link.refused, link.last_error, link.not_before = False, None, None
        link.requested_at = utcnow()
        security_log.record(self.db, "account.garmin_key_set", actor=user, target=user, commit=False)
        self.db.commit()
        return self.read(user)

    def remove_key(self, user: User) -> None:
        """Forget the key; the activities that are here stay."""
        link = self._link(user)
        if link is None:
            return
        self.db.delete(link)
        security_log.record(self.db, "account.garmin_key_removed", actor=user, target=user, commit=False)
        self.db.commit()

    def request_sync(self, user: User) -> GarminRead:
        link = self._connected(user)
        if link.refused or link.expires_on < self.today:
            raise AppError(status.HTTP_409_CONFLICT, "garmin_key_refused", "Enter a new Garmin key first")
        now = utcnow()
        # Right after a sync there is nothing new to fetch
        if link.last_sync_at is None or link.last_error or now - link.last_sync_at >= REQUEST_PAUSE:
            link.requested_at = now
            self.db.commit()
        return self.read(user)
