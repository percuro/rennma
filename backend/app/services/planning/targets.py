"""What to aim at in a session: heart rate, pace or power, and always the athlete's own impression.

The ranges are shares of a threshold and live in the rule book ([targets]). Without a threshold a
measure is left out; the impression is always there.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, fields, replace
from datetime import date
from enum import StrEnum

from .model import Modality
from .rules import Rules


class Zone(StrEnum):
    LOW = "low"
    MID = "mid"
    HIGH = "high"


class Measure(StrEnum):
    HEART_RATE = "heart_rate"
    PACE = "pace"
    POWER = "power"
    EFFORT = "effort"


@dataclass(frozen=True)
class Range:
    low: float
    high: float


@dataclass(frozen=True)
class Threshold:
    """A threshold and when it was measured; None if that is not known."""

    value: float
    day: date | None = None

    def stale(self, today: date, after_days: int) -> bool:
        return self.day is not None and (today - self.day).days > after_days


_NO_BOUNDS: Mapping[Modality, tuple[int, int]] = {}


@dataclass(frozen=True)
class Thresholds:
    """What is known about the athlete. Everything may be missing.

    heart_rate: beats a minute at the second threshold; zone_floors: Garmin's five zones, lowest first.
    run_speed and swim_speed: metres a second. power: FTP in watts.
    bounds: the athlete's own two heart rates per sport (end of easy, end of threshold); they go first.
    """

    heart_rate: Threshold | None = None
    max_heart_rate: int | None = None
    zone_floors: tuple[int, ...] | None = None
    run_speed: Threshold | None = None
    swim_speed: Threshold | None = None
    power: Threshold | None = None
    bounds: Mapping[Modality, tuple[int, int]] = field(default_factory=lambda: _NO_BOUNDS)

    def __post_init__(self) -> None:
        # Garmin's units are not written down everywhere; a value in the wrong one must not become a target
        for name, value, low, high in (
            ("heart_rate", self.heart_rate and self.heart_rate.value, 90, 220),
            ("max_heart_rate", self.max_heart_rate, 120, 230),
            ("run_speed (m/s)", self.run_speed and self.run_speed.value, 1.5, 7.0),
            ("swim_speed (m/s)", self.swim_speed and self.swim_speed.value, 0.4, 2.2),
            ("power (W)", self.power and self.power.value, 50, 600),
        ):
            if value is not None and not low <= value <= high:
                raise ValueError(f"{name} = {value} is not plausible")
        floors = self.zone_floors
        if floors is not None and (len(floors) != 5 or list(floors) != sorted(set(floors))):
            raise ValueError("zone_floors must be five rising heart rates")
        if any(not 60 <= low < high <= 230 for low, high in self.bounds.values()):
            raise ValueError("bounds must be two rising heart rates per sport")

    def with_own(self, own: Thresholds) -> Thresholds:
        """The same with everything the athlete entered themself put in front."""
        given = {f.name: getattr(own, f.name) for f in fields(own) if getattr(own, f.name)}
        given["bounds"] = {**self.bounds, **own.bounds}
        return replace(self, **given)


@dataclass(frozen=True)
class Target:
    """What to aim at in one stretch. main is what to look at first; the others are for orientation.

    heart_rate in beats a minute, speed in metres a second, power in watts, effort from 0 to 10.
    heart_rate_lags: too short for the heart rate to follow; it is a hint, not a target.
    """

    zone: Zone
    main: Measure
    effort: Range
    heart_rate: Range | None = None
    speed: Range | None = None
    power: Range | None = None
    heart_rate_lags: bool = False
    why: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()


def target(modality: Modality, zone: Zone, thresholds: Thresholds, rules: Rules, day: date, indoor: bool) -> Target:
    """The target for one stretch of a session on that day."""
    book = rules["targets"]
    why, notes = [book["rule"], book["effort"]["rule"]], []

    def usable(threshold: Threshold | None, name: str) -> Threshold | None:
        if threshold is not None and threshold.stale(day, book["stale_after_days"]):
            notes.append(f"threshold_stale:{name}")
            return None
        return threshold

    def share(section: str, threshold: Threshold) -> Range:
        why.append(book[section]["rule"])
        low, high = book[section][zone.value]
        return Range(low * threshold.value, high * threshold.value)

    speed = power = heart_rate = None
    if modality is Modality.RUN and (known := usable(thresholds.run_speed, "run_speed")):
        speed = share("pace", known)
    elif modality is Modality.SWIM and (known := usable(thresholds.swim_speed, "swim_speed")):
        speed = share("swim", known)
    elif modality is Modality.BIKE and indoor and (known := usable(thresholds.power, "power")):
        power = share("power", known)
    if modality is not Modality.SWIM:
        heart_rate, source = _heart_rate(modality, zone, thresholds, rules)
        if heart_rate is not None:
            why.append(book["heart_rate"]["rule"])
            notes.append(f"heart_rate_from:{source}")
    if modality in (Modality.TRAIL, Modality.XC_CLASSIC, Modality.XC_SKATE):
        why.append("target_terrain")

    lags = zone is Zone.HIGH and heart_rate is not None
    if power is not None:
        main = Measure.POWER
    elif speed is not None and (zone is not Zone.LOW or modality is Modality.SWIM):
        main = Measure.PACE
    elif heart_rate is not None and not lags:
        # Easy running goes by heart rate even if the pace is known: a ceiling holds uphill as well
        main = Measure.HEART_RATE
    else:
        main = Measure.EFFORT
    effort = Range(*map(float, book["effort"][zone.value]))
    return Target(zone, main, effort, heart_rate, speed, power, lags, tuple(why), tuple(notes))


def _heart_rate(modality: Modality, zone: Zone, known: Thresholds, rules: Rules) -> tuple[Range | None, str]:
    """The heart rates of a zone and where they come from: own bounds, the threshold, or Garmin's zones."""
    shares = rules["targets"]["heart_rate"]
    floor = shares["low"][0]
    if modality in known.bounds:
        first, second = known.bounds[modality]
        source = "own"
    elif known.heart_rate is not None:
        second = known.heart_rate.value
        first = second * shares["mid"][0]
        source = "threshold"
    elif known.zone_floors is not None:
        first, second = known.zone_floors[2], known.zone_floors[3]
        source = "garmin_zones"
    else:
        return None, ""
    top = max(known.max_heart_rate or second * shares["high"][1], second + 1)
    low, high = {Zone.LOW: (second * floor, first), Zone.MID: (first, second), Zone.HIGH: (second, top)}[zone]
    return Range(float(round(low)), float(round(high))), source


def thresholds_from_garmin(zones: Mapping[str, object] | None, ftp: float | None, ftp_day: date | None) -> Thresholds:
    """From Garmin's heartRateZones entry and the FTP of the last ride with power; missing or zero counts as none."""
    zones = zones or {}

    def number(key: str) -> int | None:
        value = zones.get(key)
        return int(value) if isinstance(value, int | float) and value > 0 else None

    floors = [number(f"zone{n}Floor") for n in range(1, 6)]
    at_threshold = number("lactateThresholdHeartRateUsed")
    return Thresholds(
        heart_rate=Threshold(at_threshold) if at_threshold else None,
        max_heart_rate=number("maxHeartRateUsed"),
        zone_floors=tuple(f for f in floors if f) if all(floors) else None,
        power=Threshold(float(ftp), ftp_day) if ftp else None,
    )
