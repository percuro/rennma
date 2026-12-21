"""Garmin's Personal API: a person's own key is exchanged for a token of a day, and the token
reads their activities. Endpoints as in Garmin's own client
(github.com/garmin/connect-personal-api-python); what the answers hold is in docs/garmin.md.

Garmin has limits but does not name them: at most one request a second leaves from here, and a
refusal for asking too often is passed on with the time Garmin wants to be left alone.
"""

import base64
import binascii
import json
import time
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta

import httpx

from app.config import get_garmin_url

TOKEN_PATH = "/personalapitoken-service/personal-api/personal-api-key/token"
ACTIVITIES_PATH = "/activitylist-service/activities/search/activities"
SUMMARIES_PATH = "/usersummary-service/v2/dailysummaries"
SLEEP_PATH = "/sleep-service/sleep/dailySleepSummariesByDate"
HRV_PATH = "/hrv-service/hrv/daily"
ZONES_PATH = "/biometric-service/heartRateZones/v2"
TIMEOUT_SECONDS = 30
PAUSE_SECONDS = 1.0
# A token is replaced this long before it ends, so it does not end in the middle of an import
TOKEN_MARGIN = timedelta(minutes=30)
# If a token does not say when it ends: Garmin gives them for 24 hours
TOKEN_LIFETIME = timedelta(hours=23)


class GarminError(Exception):
    """Why Garmin gave nothing. The code goes to the interface; the text never holds a key or data."""

    code = "garmin_failed"


class KeyRefused(GarminError):
    code = "garmin_key_refused"


class KeyUnreadable(KeyRefused):
    """SECRETS_KEY is another one than when the key was stored: only the person can help."""

    code = "garmin_key_unreadable"


class Unavailable(GarminError):
    code = "garmin_unavailable"


class UnexpectedAnswer(GarminError):
    code = "garmin_unexpected"


class Limited(GarminError):
    code = "garmin_limited"

    def __init__(self, retry_after: int | None):
        super().__init__("asked too often")
        self.retry_after = retry_after


def _days(first: date, last: date) -> dict[str, str | int]:
    return {"startDate": first.isoformat(), "endDate": last.isoformat()}


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def expiry_of(token: str) -> datetime:
    """When a token ends, from its own "exp"; it is not checked, only read to know when to ask again."""
    try:
        payload = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        return datetime.fromtimestamp(float(claims["exp"]), UTC).replace(tzinfo=None)
    except (IndexError, KeyError, TypeError, ValueError, OverflowError, OSError, binascii.Error):
        return utcnow() + TOKEN_LIFETIME


class GarminClient:
    """Asks Garmin for one person. `token` and `token_expires_at` are to be kept for the next time."""

    def __init__(
        self,
        key: str,
        token: str | None = None,
        token_expires_at: datetime | None = None,
        *,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self._key = key
        self.token = token
        self.token_expires_at = token_expires_at
        self._sleep = sleep
        self._asked = False
        self._http = httpx.Client(base_url=get_garmin_url(), timeout=TIMEOUT_SECONDS, transport=transport)

    def __enter__(self) -> "GarminClient":
        return self

    def __exit__(self, *_exc) -> None:
        self._http.close()

    def renew_token(self) -> None:
        response = self._send("POST", TOKEN_PATH, {"Authorization": f"ApiKey {self._key}", "Accept": "*/*"})
        if response.status_code in (401, 403):
            raise KeyRefused("the key was refused")
        self._check(response)
        token = response.text.strip().strip('"')
        if not token or len(token) > 20_000 or any(char.isspace() for char in token):
            raise UnexpectedAnswer("no token in the answer")
        self.token, self.token_expires_at = token, expiry_of(token)

    def activities(
        self, *, start: int = 0, limit: int, first_day: date | None = None, last_day: date | None = None
    ) -> list[dict]:
        """A page of activities, newest first; both days are included."""
        params: dict[str, str | int] = {"start": start, "limit": limit}
        if first_day is not None:
            params["startDate"] = first_day.isoformat()
        if last_day is not None:
            params["endDate"] = last_day.isoformat()
        answer = self._get(ACTIVITIES_PATH, params)
        if not isinstance(answer, list) or not all(isinstance(entry, dict) for entry in answer):
            raise UnexpectedAnswer("activities are not a list")
        return answer

    def summaries(self, first: date, last: date) -> object:
        """Resting heart rate, Body Battery and more for each day; both days are included."""
        return self._get(SUMMARIES_PATH, _days(first, last), extra=True)

    def sleep(self, first: date, last: date) -> object:
        return self._get(SLEEP_PATH, _days(first, last), extra=True)

    def hrv(self, first: date, last: date) -> object:
        return self._get(f"{HRV_PATH}/{first}/{last}", {}, extra=True)

    def heart_zones(self) -> object:
        return self._get(ZONES_PATH, {}, extra=True)

    def _get(self, path: str, params: dict[str, str | int], *, extra: bool = False) -> object:
        """extra: the app goes on without it, so a refusal here says nothing about the key."""
        fresh = False
        if self.token is None or self.token_expires_at is None or self.token_expires_at - TOKEN_MARGIN <= utcnow():
            self.renew_token()
            fresh = True
        response = self._send("GET", path, self._bearer(), params)
        if response.status_code == 401 and not fresh:
            # The token ended early, or its key was deleted: the key itself decides
            self.renew_token()
            response = self._send("GET", path, self._bearer(), params)
        if response.status_code in (401, 403) and not extra:
            raise KeyRefused("the token was refused")
        self._check(response)
        try:
            return response.json()
        except ValueError as exc:
            raise UnexpectedAnswer("the answer is not JSON") from exc

    def _bearer(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}", "Accept": "application/json"}

    def _send(self, method: str, path: str, headers: dict[str, str], params: dict | None = None) -> httpx.Response:
        if self._asked:
            self._sleep(PAUSE_SECONDS)
        self._asked = True
        try:
            return self._http.request(method, path, headers=headers, params=params)
        except httpx.HTTPError as exc:
            raise Unavailable(type(exc).__name__) from exc

    @staticmethod
    def _check(response: httpx.Response) -> None:
        if response.status_code == 429:
            value = response.headers.get("Retry-After", "")
            raise Limited(int(value) if value.isdecimal() else None)
        if response.status_code >= 500:
            raise Unavailable(f"HTTP {response.status_code}")
        if response.status_code != 200:
            raise UnexpectedAnswer(f"HTTP {response.status_code}")
