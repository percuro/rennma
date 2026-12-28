"""The shapes the planner works with. Plain data: nothing here reads a clock, a file or a database."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum


class Modality(StrEnum):
    """A means of training: what one actually does on a day."""

    RUN = "run"
    TRAIL = "trail"
    BIKE = "bike"
    SWIM = "swim"
    XC_CLASSIC = "xc_classic"
    XC_SKATE = "xc_skate"
    STRENGTH = "strength"
    OTHER = "other"


class Discipline(StrEnum):
    """What a goal is made of. A triathlon has three, a marathon one."""

    RUN = "run"
    TRAIL = "trail"
    BIKE = "bike"
    SWIM = "swim"
    XC = "xc"


class Phase(StrEnum):
    GENERAL = "general"
    BUILD = "build"
    SPECIFIC = "specific"
    TAPER = "taper"


class Kind(StrEnum):
    EASY = "easy"
    LONG = "long"
    THRESHOLD = "threshold"
    INTERVALS = "intervals"
    STRENGTH = "strength"
    # A side race: a hard day, but not one the planner may shorten or move
    RACE = "race"


class Focus(StrEnum):
    """What a block without a race works on."""

    BASE = "base"
    THRESHOLD = "threshold"
    VO2MAX = "vo2max"
    MAINTAIN = "maintain"
    RETURN = "return"


class Limit(StrEnum):
    """What an illness, or the days after it, leaves possible."""

    EASY = "easy"
    REST = "rest"


HARD_KINDS = frozenset({Kind.THRESHOLD, Kind.INTERVALS, Kind.RACE})
RUN_LIKE = frozenset({Modality.RUN, Modality.TRAIL})


@dataclass(frozen=True)
class Zones:
    """Three intensity ranges: below the first threshold, between the two, above the second.

    Holds shares (summing to 1) in a frame and minutes in a session.
    """

    low: float = 0.0
    mid: float = 0.0
    high: float = 0.0

    @property
    def total(self) -> float:
        return self.low + self.mid + self.high

    def shares(self) -> Zones:
        total = self.total
        return Zones(self.low / total, self.mid / total, self.high / total) if total else Zones()

    def __add__(self, other: Zones) -> Zones:
        return Zones(self.low + other.low, self.mid + other.mid, self.high + other.high)


@dataclass(frozen=True)
class Means:
    """One means of training the athlete wants to use, and when.

    months: 1 to 12, None for all year. The order of the means in a profile is the athlete's order of preference.
    max_sessions: None for no limit of their own.
    """

    modality: Modality
    months: frozenset[int] | None = None
    min_sessions: int = 0
    max_sessions: int | None = None

    def available(self, month: int) -> bool:
        return self.months is None or month in self.months


@dataclass(frozen=True)
class Goal:
    sport: str
    format: str
    day: date
    name: str = ""


@dataclass(frozen=True)
class SideRace:
    """A race on the way, in any sport: the plan makes room for it and goes on.

    minutes: how long it will probably take; None for the usual time of its distance.
    """

    sport: str
    format: str
    day: date
    name: str = ""
    minutes: int | None = None


@dataclass(frozen=True)
class TrainingBlock:
    """Weeks without a race to aim at.

    start: a Monday. hours: endurance hours a week the block starts from; None for the profile's.
    """

    sport: str
    focus: Focus
    weeks: int
    start: date
    hours: float | None = None


@dataclass(frozen=True)
class Profile:
    """What the athlete brings: hours now and at most, the days that are possible, the means.

    days and long_day: 0 is Monday. Hours are endurance hours a week; strength comes on top.
    indoor_months: when rides are planned indoors, where there is power to aim at.
    """

    hours_now: float
    hours_peak: float
    days: tuple[int, ...]
    long_day: int
    means: tuple[Means, ...]
    indoor_months: frozenset[int] = frozenset({11, 12, 1, 2, 3})

    def __post_init__(self) -> None:
        if not self.days or any(d not in range(7) for d in self.days):
            raise ValueError("days must name at least one weekday, 0 (Monday) to 6")
        if self.hours_now <= 0 or self.hours_peak <= 0:
            raise ValueError("hours must be positive")
        if not self.means:
            raise ValueError("at least one means of training is needed")


@dataclass(frozen=True)
class History:
    """What was actually done, as far as the planner needs it.

    longest_run_min_30d: the longest run or trail run of the last 30 days; None if there was none.
    recent_week_hours: endurance hours of the last weeks, newest last; empty if unknown.
    """

    longest_run_min_30d: int | None = None
    recent_week_hours: tuple[float, ...] = ()


@dataclass(frozen=True)
class WeekFrame:
    """One week of the season as a frame: how much, how hard, with what. No sessions yet.

    minutes: endurance minutes. volume_factor: below 1 in a taper week, against the last full week.
    race_day: the day of the goal, in its week only; nothing is planned on or after it.
    allocation: minutes per goal discipline and means.
    focus: what a week of a block works on; None on the way to a race.
    hard_limit: the most hard days the focus allows, below and from the hours of a low volume.
    gentle: no long session, and none longer than usual.
    restart_share: takes the place of the rule book's share after weeks with little training.
    notes: codes such as "specific_unavailable:bike"; the interface turns them into sentences.
    """

    index: int
    start: date
    phase: Phase
    minutes: int
    tid: Zones
    allocation: Mapping[Discipline, Mapping[Modality, int]]
    recovery: bool = False
    race_day: date | None = None
    volume_factor: float = 1.0
    strength_sessions: int = 0
    why: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    focus: Focus | None = None
    hard_limit: tuple[int, int] | None = None
    gentle: bool = False
    restart_share: float | None = None

    def modality_minutes(self) -> dict[Modality, int]:
        out: dict[Modality, int] = {}
        for by_modality in self.allocation.values():
            for modality, minutes in by_modality.items():
                out[modality] = out.get(modality, 0) + minutes
        return out


@dataclass(frozen=True)
class SeasonFrame:
    """The weeks up to a race, or those of a block: one of goal and block is there."""

    goal: Goal | None
    rules_version: str
    weeks: tuple[WeekFrame, ...]
    block: TrainingBlock | None = None


@dataclass(frozen=True)
class Session:
    """One planned session. zones are minutes; reps and rep_minutes describe the work of a hard one.

    indoor: a ride on the trainer. name: only a race has one.
    """

    day: date
    modality: Modality
    kind: Kind
    minutes: int
    zones: Zones
    discipline: Discipline | None = None
    reps: int = 0
    rep_minutes: int = 0
    tags: tuple[str, ...] = ()
    why: tuple[str, ...] = ()
    indoor: bool = False
    name: str = ""

    @property
    def hard(self) -> bool:
        return self.kind in HARD_KINDS


@dataclass(frozen=True)
class WeekPlan:
    frame: WeekFrame
    sessions: tuple[Session, ...]
    notes: tuple[str, ...] = ()

    def zones(self) -> Zones:
        """Minutes in the three ranges over all endurance sessions."""
        total = Zones()
        for session in self.sessions:
            total = total + session.zones
        return total

    def hard_days(self) -> list[date]:
        return sorted({s.day for s in self.sessions if s.hard})


@dataclass(frozen=True)
class Readiness:
    """How the athlete is today.

    feeling: their own impression, 1 (bad) to 5 (very good); None if not given.
    hrv_week_mean and hrv_range: the mean of the last nights against the athlete's own normal range.
    Both None while there is no baseline yet. hrv_doubtful: a low one may come from the cycle.
    night_poor: a short night and a raised resting heart rate, both together.
    hard_yesterday: what was trained yesterday counts as hard, planned or not.
    limit: from an illness; ill tells whether it is still there or just over.
    """

    feeling: int | None = None
    hrv_week_mean: float | None = None
    hrv_range: tuple[float, float] | None = None
    hrv_doubtful: bool = False
    night_poor: bool = False
    hard_yesterday: bool = False
    limit: Limit | None = None
    ill: bool = False


@dataclass(frozen=True)
class Suggestion:
    """What to do with today's session. The plan itself is never changed by this.

    action: "keep", "easier" (do `replacement` instead), "replace" (`replacement` is another sport),
    "rest", or "none" (nothing planned).
    notes: codes such as "hrv_low_feeling_good".
    """

    action: str
    session: Session | None = None
    replacement: Session | None = None
    why: tuple[str, ...] = ()
    notes: tuple[str, ...] = field(default=())
