"""A stand-in for Garmin's Personal API with made-up activities, as an httpx transport.

It answers as the real one did on 20 and 21 December 2026 (docs/garmin.md): newest first, both
days of a range included, 401 for a wrong key and for a wrong token.
"""

import base64
import json
from datetime import UTC, datetime, timedelta

import httpx

KEY = "made-up-garmin-key-1234"
KINDS = {
    "running": (1, 17),
    "trail_running": (6, 1),
    "indoor_cycling": (25, 2),
    "lap_swimming": (27, 26),
    "strength_training": (13, 29),
    "bouldering": (174, 29),
    "skate_skiing_ws": (170, 165),
}


def activity(number: int, start: str, kind: str = "running", **fields) -> dict:
    """An entry as Garmin sends it; start is local ("2026-11-24 17:42:00")."""
    type_id, parent = KINDS[kind]
    return {
        "activityId": number,
        "activityName": "Musterstadt Laufen",
        "startTimeLocal": start,
        "startTimeGMT": start,
        "activityType": {"typeId": type_id, "typeKey": kind, "parentTypeId": parent},
        "startLatitude": 48.123456,
        "startLongitude": 16.654321,
        "duration": 3600.4,
        "movingDuration": 3500.0,
        "distance": 10000.0,
        "elevationGain": 55.0,
        "averageHR": 142.0,
        "maxHR": 165.0,
        "activityTrainingLoad": 80.4,
        **{f"hrTimeInZone_{n}": seconds for n, seconds in enumerate((300.0, 2400.0, 800.0, 100.0, 0.0), start=1)},
        **fields,
    }


def jwt(expires_at: datetime, number: int) -> str:
    def part(value: dict) -> str:
        return base64.urlsafe_b64encode(json.dumps(value).encode()).rstrip(b"=").decode()

    return f"{part({'alg': 'none'})}.{part({'exp': int(expires_at.timestamp()), 'n': number})}.x"


class GarminFake:
    def __init__(self, activities: list[dict] | None = None):
        self.activities = activities or []
        self.keys = {KEY}
        self.tokens: set[str] = set()
        self.tokens_given = 0
        self.token_hours = 24
        # Every request for activities, as its parameters
        self.asked: list[dict[str, str]] = []
        # Answers given instead of the real one, first come first served; None lets one pass
        self.instead: list[httpx.Response | Exception | None] = []
        # The values of the days: path (without a range in it) → answer; asked_days: every such request
        self.days: dict[str, object] = {
            "/usersummary-service/v2/dailysummaries": {"data": []},
            "/sleep-service/sleep/dailySleepSummariesByDate": [],
            "/hrv-service/hrv/daily": {"hrvSummaries": [], "userProfilePk": 1},
            "/biometric-service/heartRateZones/v2": [],
        }
        self.asked_days: list[tuple[str, str, str]] = []
        # Called before each answer with activities: something happens while Garmin is asked
        self.meanwhile = lambda: None
        self.transport = httpx.MockTransport(self.answer)

    def answer(self, request: httpx.Request) -> httpx.Response:
        scheme, _, secret = request.headers["Authorization"].partition(" ")
        if request.url.path.endswith("/personal-api-key/token"):
            if request.method != "POST" or scheme != "ApiKey" or secret not in self.keys:
                return httpx.Response(401)
            self.tokens_given += 1
            token = jwt(datetime.now(UTC) + timedelta(hours=self.token_hours), self.tokens_given)
            self.tokens.add(token)
            return httpx.Response(200, text=token)
        if (path := next((path for path in self.days if request.url.path.startswith(path)), None)) is not None:
            if scheme != "Bearer" or secret not in self.tokens:
                return httpx.Response(401)
            rest = request.url.path.removeprefix(path).strip("/").split("/")
            params = request.url.params
            first, last = rest if len(rest) == 2 else (params.get("startDate", ""), params.get("endDate", ""))
            self.asked_days.append((path, first, last))
            answer = self.days[path]
            return answer if isinstance(answer, httpx.Response) else httpx.Response(200, json=answer)
        assert request.url.path == "/activitylist-service/activities/search/activities", request.url.path
        if scheme != "Bearer" or secret not in self.tokens:
            return httpx.Response(401)
        params = dict(request.url.params)
        self.asked.append(params)
        self.meanwhile()
        if self.instead and (special := self.instead.pop(0)) is not None:
            if isinstance(special, Exception):
                raise special
            return special
        found = [
            entry
            for entry in sorted(self.activities, key=lambda entry: entry["startTimeLocal"], reverse=True)
            if params.get("startDate", "") <= entry["startTimeLocal"][:10] <= params.get("endDate", "9999")
        ]
        start = int(params["start"])
        return httpx.Response(200, json=found[start : start + int(params["limit"])])
