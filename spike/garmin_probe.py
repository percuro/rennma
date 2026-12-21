#!/usr/bin/env python3
"""What does Garmin's Personal API give for one's own account?

Asks every documented endpoint that matters for rennma once and writes down the *shape* of each
answer: field names and types, how many entries, how long it took. Never values: the report can be
read and shared without showing anyone's sleep or pulse.

    python3 garmin_probe.py              ask Garmin, write the report
    python3 garmin_probe.py --selftest   check the shape function, no network

The key:      ~/.config/rennma/garmin.env   (GARMIN_API_KEY=..., chmod 600), or the environment
              variable GARMIN_PERSONAL_API_KEY. It is sent to Garmin's token endpoint only and is
              never printed.
The report:   ~/.cache/rennma/probe/report.md
The answers:  ~/.cache/rennma/probe/raw/      (the real data, readable by the owner only; outside
              any synced folder; delete when done)

Standard library only. Endpoints and the token exchange are taken from Garmin's own client
(github.com/garmin/connect-personal-api-python, Apache-2.0). About 20 requests, one per second.
"""

from __future__ import annotations

import base64
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import date, timedelta
from pathlib import Path

BASE = "https://personal.connectapi.garmin.com"
TOKEN_PATH = "/personalapitoken-service/personal-api/personal-api-key/token"
KEY_FILE = Path.home() / ".config" / "rennma" / "garmin.env"
OUT = Path.home() / ".cache" / "rennma" / "probe"
PAUSE_SECONDS = 1.2
# Values of these keys are kinds, not measurements; the report may name them
NAMED_VALUES = {"typeKey", "parentTypeKey", "sleepWindowConfirmationType", "status", "feedbackPhrase"}

ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ISO_MOMENT = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}")


def shape(value: object, key: str = "", depth: int = 0) -> object:
    """The structure of an answer without its values."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    if isinstance(value, str):
        if key in NAMED_VALUES and len(value) <= 40:
            return f"str = {value!r}"
        if ISO_DATE.match(value):
            return "date"
        if ISO_MOMENT.match(value):
            return "datetime"
        return "str"
    if depth >= 7:
        return "…"
    if isinstance(value, list):
        if not value:
            return ["(empty)"]
        merged: object = None
        for item in value[:5]:
            merged = merge(merged, shape(item, key, depth + 1))
        return [f"({len(value)} entries)", merged]
    if isinstance(value, dict):
        keys = list(value)
        # A map from timestamps or ids to entries: one entry stands for all
        if len(keys) > 8 and all(re.fullmatch(r"[\d:T .Z+-]+", str(k)) for k in keys):
            return {f"<{len(keys)} keys like a number or a time>": shape(value[keys[0]], "", depth + 1)}
        return {str(k): shape(v, str(k), depth + 1) for k, v in value.items()}
    return type(value).__name__


def merge(a: object, b: object) -> object:
    """Two shapes of entries of the same list: every field that occurs, with every type it had."""
    if a is None:
        return b
    if isinstance(a, dict) and isinstance(b, dict):
        return {k: merge(a.get(k), b[k]) if k in b else a[k] for k in list(a) + [k for k in b if k not in a]}
    if isinstance(a, list) and isinstance(b, list):
        return a if len(a) >= len(b) else b
    if a == b:
        return a
    if isinstance(a, str) and isinstance(b, str):
        kinds = sorted(set(a.split(" | ")) | set(b.split(" | ")))
        return " | ".join(kinds)
    return a


def tree(value: object, indent: int = 0) -> list[str]:
    pad = "  " * indent
    if isinstance(value, dict):
        lines = []
        for k, v in value.items():
            if isinstance(v, (dict, list)):
                lines.append(f"{pad}{k}:")
                lines.extend(tree(v, indent + 1))
            else:
                lines.append(f"{pad}{k}: {v}")
        return lines or [f"{pad}(no fields)"]
    if isinstance(value, list):
        if len(value) == 1:
            return [f"{pad}{value[0]}"]
        return [f"{pad}list {value[0]}, each:"] + tree(value[1], indent + 1)
    return [f"{pad}{value}"]


def read_key() -> str:
    key = os.environ.get("GARMIN_PERSONAL_API_KEY", "").strip()
    if not key and KEY_FILE.exists():
        if KEY_FILE.stat().st_mode & 0o077:
            sys.exit(f"{KEY_FILE} is readable by others: chmod 600 {KEY_FILE}")
        for line in KEY_FILE.read_text().splitlines():
            if line.startswith("GARMIN_API_KEY="):
                key = line.split("=", 1)[1].strip().strip("\"'")
    if not key:
        sys.exit(f"No key: put it into {KEY_FILE} after GARMIN_API_KEY= and run again.")
    return key


def bearer_token() -> str:
    """A token for a day, from the key. Kept beside the answers so a second run asks for no new one."""
    cache = OUT / "token.json"
    if cache.exists():
        kept = json.loads(cache.read_text())
        if kept["expires_at"] - time.time() > 3600:
            return kept["access_token"]
    request = urllib.request.Request(
        BASE + TOKEN_PATH, method="POST", headers={"Accept": "*/*", "Authorization": f"ApiKey {read_key()}"}
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            token = response.read().decode().strip()
    except urllib.error.HTTPError as error:
        sys.exit(f"Garmin refused the key: HTTP {error.code}. Is it complete, and not expired or deleted?")
    payload = token.split(".")[1]
    expires_at = float(json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))["exp"])
    cache.write_text(json.dumps({"access_token": token, "expires_at": expires_at}))
    cache.chmod(0o600)
    return token


class Probe:
    def __init__(self, token: str) -> None:
        self.token = token
        self.results: list[dict] = []

    def get(self, name: str, path: str, params: dict | None = None, *, binary: bool = False) -> object:
        url = BASE + path + (f"?{urllib.parse.urlencode(params)}" if params else "")
        request = urllib.request.Request(
            url, headers={"Authorization": f"Bearer {self.token}", "Accept": "*/*" if binary else "application/json"}
        )
        result: dict = {"name": name, "path": path + (f"?{urllib.parse.urlencode(params)}" if params else "")}
        started = time.monotonic()
        body = b""
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                body = response.read()
                result["status"] = response.status
                headers = response.headers
        except urllib.error.HTTPError as error:
            result["status"] = error.code
            headers = error.headers
            # What Garmin says about the refusal; no data of the account in it
            result["error"] = error.read()[:300].decode(errors="replace")
        except (urllib.error.URLError, TimeoutError) as error:
            result["status"] = f"no answer ({error})"
            headers = {}
        result["ms"] = round((time.monotonic() - started) * 1000)
        result["bytes"] = len(body)
        result["limits"] = {k: v for k, v in dict(headers).items() if re.search(r"rate|limit|retry|quota", k, re.I)}
        data: object = None
        if body and binary:
            (OUT / "raw" / f"{name}.bin").write_bytes(body)
            try:
                with zipfile.ZipFile(io.BytesIO(body)) as archive:
                    result["shape"] = {"zip with": [f"{Path(i.filename).suffix or '(no suffix)'}, {i.file_size} bytes" for i in archive.infolist()]}
            except zipfile.BadZipFile:
                result["shape"] = f"{len(body)} bytes, not a zip"
        elif body:
            (OUT / "raw" / f"{name}.json").write_bytes(body)
            try:
                data = json.loads(body)
                result["shape"] = shape(data)
            except json.JSONDecodeError:
                result["shape"] = f"{len(body)} bytes, not JSON"
        self.results.append(result)
        print(f"{result['status']}  {result['ms']:>5} ms  {result['bytes']:>8} B  {name}")
        time.sleep(PAUSE_SECONDS)
        return data


def first_activity_id(found: object) -> object:
    entries = found if isinstance(found, list) else next((v for v in found.values() if isinstance(v, list)), []) if isinstance(found, dict) else []
    for entry in entries:
        if isinstance(entry, dict) and "activityId" in entry:
            return entry["activityId"]
    return None


def count(found: object) -> int:
    if isinstance(found, list):
        return len(found)
    if isinstance(found, dict):
        return max((len(v) for v in found.values() if isinstance(v, list)), default=0)
    return 0


def run() -> None:
    (OUT / "raw").mkdir(parents=True, exist_ok=True)
    OUT.chmod(0o700)
    (OUT / "raw").chmod(0o700)
    probe = Probe(bearer_token())
    today = date.today()
    d = lambda days: (today - timedelta(days=days)).isoformat()  # noqa: E731
    week = {"startDate": d(7), "endDate": d(0)}

    probe.get("profile-settings", "/userprofile-service/userprofile/settings")
    recent = probe.get("activities-recent", "/activitylist-service/activities/search/activities", {"start": 0, "limit": 5})
    activity = first_activity_id(recent)
    if activity is not None:
        probe.get("activity", f"/activity-service/activity/{activity}")
        probe.get("activity-workouts", f"/activity-service/activity/{activity}/workouts")
        probe.get("activity-file", f"/download-service/files/activity/{activity}", binary=True)
    probe.get("daily-summaries", "/usersummary-service/v2/dailysummaries", week)
    probe.get("sleep-night", "/sleep-service/sleep/dailySleep", {"date": d(0)})
    probe.get("sleep-summaries", "/sleep-service/sleep/dailySleepSummariesByDate", week)
    probe.get("hrv-night", f"/hrv-service/hrv/{d(0)}")
    probe.get("hrv-summaries", f"/hrv-service/hrv/daily/{d(7)}/{d(0)}")
    probe.get("body-battery", "/wellness-service/wellness/bodyBattery/reports/daily", week)
    probe.get("vo2max", f"/metrics-service/metrics/maxmet/daily/{d(28)}/{d(0)}")
    probe.get("heart-rate-zones", "/biometric-service/heartRateZones/v2")
    probe.get("heart-rate-day", "/wellness-service/wellness/dailyHeartRate", {"date": d(0)})
    probe.get("stress", f"/usersummary-service/stats/stress/daily/{d(7)}/{d(0)}")
    probe.get("wellness-activities", f"/wellnessactivity-service/activity/summary/range/{d(7)}/{d(0)}")

    # How far back: a month one, two and five years ago
    history = []
    for years in (1, 2, 5):
        found = probe.get(
            f"activities-{years}y-ago", "/activitylist-service/activities/search/activities",
            {"start": 0, "limit": 20, "startDate": d(365 * years + 30), "endDate": d(365 * years)},
        )
        history.append((years, count(found)))
    probe.get("sleep-summaries-1y-ago", "/sleep-service/sleep/dailySleepSummariesByDate", {"startDate": d(372), "endDate": d(365)})
    # A long range in one request: does it answer, and how long does it take?
    probe.get("daily-summaries-90d", "/usersummary-service/v2/dailysummaries", {"startDate": d(90), "endDate": d(0)})

    lines = [
        "# Garmin Personal API: what it gives",
        "",
        f"Asked on {today.isoformat()}. Shapes only: field names and types, no values.",
        "",
        "| Probe | Status | ms | Bytes | Limit headers |",
        "|---|---|---|---|---|",
    ]
    for r in probe.results:
        limits = ", ".join(f"{k}: {v}" for k, v in r["limits"].items()) or "–"
        lines.append(f"| {r['name']} | {r['status']} | {r['ms']} | {r['bytes']} | {limits} |")
    lines += ["", "Activities in a month, by how long ago: " + ", ".join(f"{y} y: {n}" for y, n in history), ""]
    for r in probe.results:
        lines += [f"## {r['name']}", "", f"`GET {r['path']}` → {r['status']}", ""]
        if "error" in r:
            lines += ["Garmin said:", "", "```", r["error"], "```", ""]
        if "shape" in r:
            lines += ["```", *tree(r["shape"]), "```", ""]
    report = OUT / "report.md"
    report.write_text("\n".join(lines))
    report.chmod(0o600)
    print(f"\nReport: {report}\nAnswers (real data): {OUT / 'raw'}")


def selftest() -> None:
    sample = {
        "activities": [
            {"activityId": 1, "startTimeLocal": "2026-12-17 17:42:00", "distance": 7100.0, "activityType": {"typeKey": "running"}, "averageHR": 142.0},
            {"activityId": 2, "startTimeLocal": "2026-12-16 18:00:00", "distance": None, "activityType": {"typeKey": "cycling"}},
        ],
        "calendarDate": "2026-12-20",
        "name": "someone",
    }
    got = shape(sample)
    text = "\n".join(tree(got))
    assert "someone" not in text and "7100" not in text and "142" not in text, text
    assert "typeKey: str = 'cycling' | str = 'running'" in text, text
    assert "distance: float | null" in text, text
    assert "calendarDate: date" in text and "startTimeLocal: datetime" in text, text
    assert first_activity_id(sample) == 1 and count(sample) == 2
    print(text)
    print("ok")


if __name__ == "__main__":
    selftest() if "--selftest" in sys.argv else run()
