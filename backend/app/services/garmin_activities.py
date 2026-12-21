"""One entry of Garmin's list of activities, read into the columns of an Activity.

Every field may be missing: older activities have no zones and no power, strength has no distance.
Garmin writes 0 where nothing was measured, so a 0 counts as "not known". Where an activity
started and its title (it usually names the place) are left out on purpose.
"""

import math
from datetime import datetime

from app.models.activity import ZONES
from app.services.activity_groups import group_of


def _number(entry: dict, *keys: str) -> float | None:
    """The first of these fields that holds a number above 0."""
    for key in keys:
        value = entry.get(key)
        if isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value) and value > 0:
            return float(value)
    return None


def _whole(entry: dict, *keys: str) -> int | None:
    value = _number(entry, *keys)
    return round(value) if value is not None else None


def _moment(entry: dict, key: str) -> datetime | None:
    value = entry.get(key)
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value).replace(tzinfo=None, microsecond=0)
    except ValueError:
        return None


def _zones(entry: dict) -> list[int | None]:
    values = [_whole(entry, f"hrTimeInZone_{number}") for number in range(1, ZONES + 1)]
    if not any(values):
        # Five zones without a second in them: the pulse was not measured
        return [None] * ZONES
    return [value or 0 for value in values]


def read(entry: dict) -> dict | None:
    """The columns of an activity, or None if there is no number or no start to file it under."""
    garmin_id, started = entry.get("activityId"), _moment(entry, "startTimeLocal")
    if not isinstance(garmin_id, int) or isinstance(garmin_id, bool) or started is None:
        return None
    kind = entry.get("activityType")
    kind = kind if isinstance(kind, dict) else {}
    type_key = kind.get("typeKey")
    type_key = type_key[:60] if isinstance(type_key, str) and type_key else "other"
    parent = kind.get("parentTypeId")
    return {
        "garmin_id": garmin_id,
        "type_key": type_key,
        "group": group_of(type_key, parent if isinstance(parent, int) else None),
        "started_local": started,
        "day": started.date(),
        "started_at": _moment(entry, "startTimeGMT"),
        "seconds": _whole(entry, "duration", "elapsedDuration") or 0,
        "moving_seconds": _whole(entry, "movingDuration"),
        "meters": _number(entry, "distance"),
        "climb_meters": _number(entry, "elevationGain"),
        "heart_rate": _whole(entry, "averageHR"),
        "max_heart_rate": _whole(entry, "maxHR"),
        **{f"zone{number}": value for number, value in enumerate(_zones(entry), start=1)},
        "load": _number(entry, "activityTrainingLoad"),
        "power": _whole(entry, "avgPower"),
        "normalized_power": _whole(entry, "normPower"),
        "sets": _whole(entry, "activeSets", "totalSets"),
        "reps": _whole(entry, "totalReps"),
    }
