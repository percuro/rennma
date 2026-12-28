"""Garmin's values of a day as this app keeps them. Pure: answers in, columns of DailyValues out.

Each function takes the whole answer of one endpoint and returns {day: {column: value}}. What is
not there, not a number or 0 is no value; only no floors on a day with steps are really 0.
UnexpectedAnswer if the answer is built differently.
"""

from datetime import UTC, date, datetime, timedelta

from app.services.garmin_client import UnexpectedAnswer

Days = dict[date, dict[str, int | bool | datetime | None]]

# Longer than this between falling asleep and waking up is no night but an odd answer
LONGEST_NIGHT = timedelta(hours=24)


def _entries(found: object, what: str) -> list[dict]:
    if not isinstance(found, list) or not all(isinstance(entry, dict) for entry in found):
        raise UnexpectedAnswer(f"{what} are not a list")
    return found


def _day(entry: dict) -> date | None:
    try:
        return date.fromisoformat(str(entry.get("calendarDate"))[:10])
    except ValueError:
        return None


def _number(entry: object, *path: str) -> int | None:
    for key in path:
        entry = entry.get(key) if isinstance(entry, dict) else None
    if isinstance(entry, bool) or not isinstance(entry, int | float) or entry <= 0:
        return None
    return round(entry)


def _floors(entry: dict, steps: int | None) -> int | None:
    """0 is an ordinary day here, but only if the watch was worn: without steps it is no value."""
    if steps is None:
        return None
    found = _number(entry, "movement", "floorsAscended", "value")
    if found is not None:
        return found
    movement = entry["movement"].get("floorsAscended")
    return 0 if isinstance(movement, dict) and movement.get("value") == 0 else None


def summaries(answer: object) -> Days:
    """Resting heart rate, steps, floors, stress and Body Battery."""
    found = answer.get("data") if isinstance(answer, dict) else None
    return {
        day: {
            "steps": (steps := _number(entry, "movement", "steps", "value")),
            "floors": _floors(entry, steps),
            "stress": _number(entry, "stress", "avgLevel"),
            "resting_heart_rate": _number(entry, "heartRate", "restingValue"),
            "battery_low": _number(entry, "bodyBattery", "minValue"),
            "battery_high": _number(entry, "bodyBattery", "maxValue"),
            "battery_last": _number(entry, "bodyBattery", "latestValue"),
            "battery_charged": _number(entry, "bodyBattery", "chargedValue"),
            "battery_drained": _number(entry, "bodyBattery", "drainedValue"),
        }
        for entry in _entries(found, "daily summaries")
        if (day := _day(entry))
    }


def _clock(entry: dict, key: str) -> datetime | None:
    """What the clock on the wall showed: Garmin sends it as milliseconds, as if it were UTC."""
    milliseconds = _number(entry, key)
    try:
        return datetime.fromtimestamp(milliseconds // 1000, UTC).replace(tzinfo=None) if milliseconds else None
    except (OverflowError, ValueError, OSError):
        return None


def _hours_of_sleep(entry: dict, day: date) -> dict[str, datetime | None]:
    start, end = _clock(entry, "sleepStartTimestampLocal"), _clock(entry, "sleepEndTimestampLocal")
    known = start is not None and end is not None and timedelta(0) < end - start <= LONGEST_NIGHT
    if not known or abs(end.date() - day) > timedelta(days=1):
        start = end = None
    return {"sleep_start": start, "sleep_end": end}


def sleep(answer: object) -> Days:
    out: Days = {}
    for entry in _entries(answer, "nights"):
        day, seconds = _day(entry), _number(entry, "sleepTimeSeconds")
        # Two for one day: the longer one is the night
        if day is None or seconds is None or seconds < (out.get(day, {}).get("sleep_seconds") or 0):
            continue
        out[day] = {
            "sleep_seconds": seconds,
            "sleep_score": _number(entry, "sleepScores", "overall", "value"),
            **_hours_of_sleep(entry, day),
        }
    return out


def hrv(answer: object) -> Days:
    if not isinstance(answer, dict):
        raise UnexpectedAnswer("the HRV is not an object")
    # No key at all: not a single night yet
    found = _entries(answer.get("hrvSummaries") or [], "HRV summaries")
    return {
        day: {
            "hrv": _number(entry, "lastNightAvg"),
            "hrv_learning": entry.get("status") in (None, "NONE")
            or str(entry.get("feedbackPhrase", "")).startswith("ONBOARDING"),
        }
        for entry in found
        if (day := _day(entry))
    }


ZONE_FIELDS = (
    *(f"zone{number}Floor" for number in range(1, 6)),
    "maxHeartRateUsed",
    "lactateThresholdHeartRateUsed",
)


def heart_zones(answer: object) -> dict[str, int] | None:
    """The person's heart rate zones, the ones for all sports if Garmin has several."""
    entries = _entries(answer, "heart rate zones")
    entry = next((e for e in entries if e.get("sport") == "DEFAULT"), entries[0] if entries else None)
    zones = {name: value for name in ZONE_FIELDS if (value := _number(entry, name)) is not None}
    return zones or None
