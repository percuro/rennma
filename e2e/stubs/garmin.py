"""A stand-in for Garmin's Personal API with made-up activities, for the end-to-end tests.

    python garmin.py 5601

Every key that starts with "e2e-" is a person of its own, so tests that run at the same time do
not disturb each other: "e2e-full-…" has trained for over a year (four pages of a hundred),
"e2e-few-…" only this week. Any other key is refused. PUT /_e2e {"key": …, "down": true} lets
Garmin fail for a key, {"add": true} adds an activity of today.

The nights: "e2e-full-…" has four weeks of them, "e2e-few-…" three, for which Garmin is still
learning, and no Body Battery.

It answers as the real one did in December 2026 (docs/garmin.md). Only the standard library.
"""

import base64
import json
import sys
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

# kind, Garmin's numbers for it, hour of the start, minutes, km, days between two of them
PATTERN = [
    ("running", (1, 17), 17, 48, 8.4, 2),
    ("indoor_cycling", (25, 2), 18, 75, 31.0, 3),
    ("lap_swimming", (27, 26), 7, 45, 1.8, 6),
    ("strength_training", (13, 29), 19, 25, None, 5),
    ("bouldering", (174, 29), 16, 90, None, 13),
    ("skate_skiing_ws", (170, 165), 9, 95, 18.5, 29),
]
FULL_DAYS = 420
# Garmin has neither zones nor load nor power for what is older than this
OLD_DAYS = 300


def activity(number: int, day: date, kind: str, ids: tuple[int, int], hour: int, minutes: int, km: float | None) -> dict:
    seconds = minutes * 60 + number % 60
    entry = {
        "activityId": number,
        "activityName": "Musterstadt",
        "startTimeLocal": f"{day} {hour:02}:{number % 60:02}:00",
        "startTimeGMT": f"{day} {hour - 1:02}:{number % 60:02}:00",
        "activityType": {"typeId": ids[0], "typeKey": kind, "parentTypeId": ids[1]},
        "startLatitude": 48.123456,
        "startLongitude": 16.654321,
        "duration": seconds + 0.4,
        "movingDuration": seconds - 90.0,
        "distance": km * 1000 if km else 0.0,
        "averageHR": 128.0 + number % 30,
        "maxHR": 162.0 + number % 20,
    }
    if (date.today() - day).days <= OLD_DAYS:
        shares = (0.1, 0.55, 0.25, 0.1, 0.0)
        entry |= {f"hrTimeInZone_{n}": seconds * share for n, share in enumerate(shares, start=1)}
        entry["activityTrainingLoad"] = minutes * 1.4
        if kind == "indoor_cycling":
            entry |= {"avgPower": 165.0, "normPower": 178.0}
        if kind == "strength_training":
            entry |= {"activeSets": 14, "totalReps": 122}
    return entry


def activities_of(key: str) -> list[dict]:
    today, days = date.today(), FULL_DAYS if key.startswith("e2e-full-") else 3
    # One of today, whatever weekday the tests run on
    entries = [activity(90_000, today, "running", (1, 17), 6, 40, 7.1)]
    for back in range(1, days):
        for place, (kind, ids, hour, minutes, km, every) in enumerate(PATTERN):
            if back % every == place % every:
                entries.append(activity(80_000 - back * 10 - place, today - timedelta(days=back), kind, ids, hour, minutes, km))
    return sorted(entries, key=lambda entry: entry["startTimeLocal"], reverse=True)


def days_of(key: str, first: str, last: str) -> list[tuple[str, int]]:
    """The days of a range with values, each with a number that wanders a little."""
    today, count = date.today(), 60 if key.startswith("e2e-full-") else 3
    days = [today - timedelta(days=back) for back in reversed(range(count))]
    return [(f"{day}", (day.toordinal() * 7) % 11 - 5) for day in days if first <= f"{day}" <= last]


def summary(key: str, day: str, turn: int) -> dict:
    battery = {}
    if key.startswith("e2e-full-"):
        battery = {"minValue": 24 + turn, "maxValue": 86 + turn, "latestValue": 61 + turn, "chargedValue": 55 + turn, "drainedValue": 48}
    # Today is not over: fewer than any challenge asks for, whatever the date
    steps = 4200 if day == f"{date.today()}" else 7400 + turn * 310
    return {
        "calendarDate": day,
        "heartRate": {"minValue": 44, "maxValue": 162, "restingValue": 49 + turn // 3},
        "bodyBattery": battery,
        "movement": {"steps": {"value": steps}, "floorsAscended": {"value": 8.0 + turn}},
        "stress": {"avgLevel": 29 + turn},
    }


def night(day: str, turn: int) -> dict:
    seconds = 26_100 + turn * 700
    # Up at a quarter past six; "local" is the wall clock written as if it were UTC, as Garmin does it
    up = int(datetime.fromisoformat(f"{day}T06:15:00+00:00").timestamp()) + turn * 60
    return {
        "calendarDate": day,
        "sleepTimeSeconds": seconds,
        "sleepScores": {"overall": {"value": 78 + turn, "qualifierKey": "GOOD"}},
        "sleepStartTimestampLocal": (up - seconds - 900) * 1000,
        "sleepEndTimestampLocal": up * 1000,
        "sleepStartTimestampGMT": (up - seconds - 4500) * 1000,
        "sleepEndTimestampGMT": (up - 3600) * 1000,
    }


def hrv(key: str, day: str, turn: int) -> dict:
    learning = not key.startswith("e2e-full-")
    return {
        "calendarDate": day,
        "lastNightAvg": 58 + turn,
        "status": "NONE" if learning else "BALANCED",
        "feedbackPhrase": "ONBOARDING_2" if learning else "HRV_BALANCED_1",
    }


ZONES = {
    "sport": "DEFAULT", "maxHeartRateUsed": 188, "lactateThresholdHeartRateUsed": 168,
    "zone1Floor": 94, "zone2Floor": 113, "zone3Floor": 132, "zone4Floor": 150, "zone5Floor": 169,
}  # fmt: skip


def wellness(key: str, path: str, params: dict[str, str]) -> object | None:
    """The answers about nights and days; None for a path there is nothing at."""
    first, last = params.get("startDate", ""), params.get("endDate", "")
    if path == "/usersummary-service/v2/dailysummaries":
        return {"data": [summary(key, day, turn) for day, turn in days_of(key, first, last)]}
    if path == "/sleep-service/sleep/dailySleepSummariesByDate":
        return [night(day, turn) for day, turn in days_of(key, first, last)]
    if path.startswith("/hrv-service/hrv/daily/"):
        first, last = path.split("/")[-2:]
        return {"hrvSummaries": [hrv(key, day, turn) for day, turn in days_of(key, first, last)], "userProfilePk": 1}
    if path == "/biometric-service/heartRateZones/v2":
        return [ZONES]
    return None


class People(dict):
    def __missing__(self, key: str) -> dict:
        self[key] = {"activities": activities_of(key), "down": False}
        return self[key]


PEOPLE = People()


def token_of(key: str) -> str:
    def part(value: dict) -> str:
        return base64.urlsafe_b64encode(json.dumps(value).encode()).rstrip(b"=").decode()

    ends = int((datetime.now() + timedelta(hours=24)).timestamp())
    return f"{part({'alg': 'none'})}.{part({'exp': ends, 'key': key})}.x"


def key_of(token: str) -> str:
    try:
        part = token.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))["key"]
    except (IndexError, KeyError, ValueError):
        return ""


class Garmin(BaseHTTPRequestHandler):
    def reply(self, status: int, body: object = None) -> None:
        data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/plain" if isinstance(body, str) else "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def secret(self, scheme: str) -> str:
        given, _, value = self.headers.get("Authorization", "").partition(" ")
        return value if given == scheme else ""

    def do_POST(self) -> None:
        key = self.secret("ApiKey")
        if not self.path.endswith("/personal-api-key/token"):
            self.reply(404)
        elif not key.startswith("e2e-"):
            self.reply(401)
        else:
            self.reply(503) if PEOPLE[key]["down"] else self.reply(200, token_of(key))

    def do_GET(self) -> None:
        url = urlsplit(self.path)
        key = key_of(self.secret("Bearer"))
        if not key:
            return self.reply(401)
        person = PEOPLE[key]
        if person["down"]:
            return self.reply(503)
        params = {name: values[0] for name, values in parse_qs(url.query).items()}
        if url.path != "/activitylist-service/activities/search/activities":
            answer = wellness(key, url.path, params)
            return self.reply(404) if answer is None else self.reply(200, answer)
        first, last = params.get("startDate", ""), params.get("endDate", "9999")
        found = [entry for entry in person["activities"] if first <= entry["startTimeLocal"][:10] <= last]
        start = int(params.get("start", 0))
        return self.reply(200, found[start : start + int(params.get("limit", 20))])

    def do_PUT(self) -> None:
        if self.path != "/_e2e":
            return self.reply(404)
        wanted = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        person = PEOPLE[wanted["key"]]
        person["down"] = wanted.get("down", person["down"])
        if wanted.get("add"):
            number = 95_000 + len(person["activities"])
            person["activities"].insert(0, activity(number, date.today(), "yoga", (163, 29), 21, 30, None))
        return self.reply(200, {})

    def log_message(self, *_args) -> None:
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Garmin).serve_forever()
