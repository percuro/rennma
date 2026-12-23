"""A session as the stretches one actually does: warm-up, repetitions, pauses, cool-down, each with its target.

The display, the calendar and the workout files all start from this.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .model import Kind, Session
from .rules import Rules
from .targets import Target, Thresholds, Zone, target


class Role(StrEnum):
    WARMUP = "warmup"
    STEADY = "steady"
    WORK = "work"
    RECOVERY = "recovery"
    COOLDOWN = "cooldown"


@dataclass(frozen=True)
class Step:
    role: Role
    seconds: int
    target: Target


@dataclass(frozen=True)
class Block:
    """Steps done one after the other, the whole of it `repeat` times."""

    steps: tuple[Step, ...]
    repeat: int = 1

    @property
    def seconds(self) -> int:
        return self.repeat * sum(s.seconds for s in self.steps)


@dataclass(frozen=True)
class Workout:
    """blocks is empty for strength: a time and a day, no content."""

    session: Session
    blocks: tuple[Block, ...]

    @property
    def seconds(self) -> int:
        return sum(b.seconds for b in self.blocks)

    def targets(self) -> list[Target]:
        return [s.target for b in self.blocks for s in b.steps]


def build_workout(session: Session, thresholds: Thresholds, rules: Rules) -> Workout:
    """The stretches of a session. They add up to exactly its minutes; strength and a race have none."""
    if session.kind in (Kind.STRENGTH, Kind.RACE):
        return Workout(session, ())

    def aim(zone: Zone) -> Target:
        return target(session.modality, zone, thresholds, rules, session.day, session.indoor)

    easy = aim(Zone.LOW)
    total = session.minutes * 60
    if not session.reps:
        return Workout(session, (Block((Step(Role.STEADY, total, easy),)),))

    sess, info = rules["sessions"], rules.modality(session.modality)
    high = session.kind is Kind.INTERVALS
    work = session.rep_minutes * 60
    pause = _quarter(work * sess["high_recovery_ratio" if high else "mid_recovery_ratio"])
    around = total - session.reps * (work + pause)
    needed = 60 * (info["warmup"] + info["cooldown"]) * sess["shortest_scale"]
    if around < needed:
        # The planner fits the work to the minute, the pauses give way first; at least half of one stays
        spare = total - session.reps * work - needed
        pause = max(_quarter(pause / 2), min(pause, int(spare / session.reps) // 15 * 15))
        around = total - session.reps * (work + pause)
    if around < 120:
        raise ValueError(f"{session.minutes} min are too short for {session.reps} × {session.rep_minutes} min")
    warmup = round(around * info["warmup"] / (info["warmup"] + info["cooldown"]) / 60) * 60
    hard = aim(Zone.HIGH if high else Zone.MID)
    return Workout(
        session,
        (
            Block((Step(Role.WARMUP, warmup, easy),)),
            Block((Step(Role.WORK, work, hard), Step(Role.RECOVERY, pause, easy)), session.reps),
            Block((Step(Role.COOLDOWN, around - warmup, easy),)),
        ),
    )


def _quarter(seconds: float) -> int:
    """Rounded to 15 seconds, at least 15."""
    return max(15, round(seconds / 15) * 15)
