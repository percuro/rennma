"""How hard an activity was, on a scale of five: 0 easy, 1 steady, 2 brisk, 3 hard, 4 very hard. Pure."""

from collections.abc import Mapping, Sequence

# This share of the time counts: less of it is a hill or the last minute, not the character of a session
SHARE = 0.2


def intensity(
    zones: Sequence[int] | None, heart_rate: int | None = None, floors: Mapping[str, int] | None = None
) -> int | None:
    """From the seconds in the five heart rate zones: the highest zone in which, or above which, at
    least a fifth of the time was spent. Zone 1 is 0, zone 5 is 4.

    Without them, from the average heart rate: the zone it falls into, by the person's own zones
    (`floors`, garmin_days.ZONE_FIELDS). An average hides intervals, so this one reads lower.
    None without a heart rate, or when the zones of the person are not known either.
    """
    if zones is not None and (total := sum(zones)) > 0:
        above = 0
        for zone in range(len(zones) - 1, 0, -1):
            above += zones[zone]
            if above >= SHARE * total:
                return zone
        return 0
    if heart_rate is None or not floors:
        return None
    starts = [floors.get(f"zone{number}Floor") for number in range(2, 6)]
    if any(start is None for start in starts) or starts != sorted(starts):
        return None
    return sum(heart_rate >= start for start in starts)
