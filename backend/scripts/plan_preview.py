#!/usr/bin/env python3
"""Print an example season to look at: the frame week by week, and the sessions of chosen weeks
as they come out if every week before was done as planned.

    python3 scripts/plan_preview.py                    the examples by name
    python3 scripts/plan_preview.py triathlon_winter   one of them, with the sessions of weeks 1, 2 and others
    python3 scripts/plan_preview.py triathlon_winter 5 30
    python3 scripts/plan_preview.py triathlon_winter 5 --steps   with the stretches and targets, for made-up thresholds

The examples are the ones the tests compare against (tests/planning_examples.py).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.planning import Rules, Threshold, Thresholds, build_frame, build_workout, text  # noqa: E402
from tests.planning_examples import EXAMPLES, walk  # noqa: E402

DAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
MADE_UP = Thresholds(
    heart_rate=Threshold(165), run_speed=Threshold(3.4), swim_speed=Threshold(0.95), power=Threshold(230)
)
PHASES = {"general": "Grundlage", "build": "Aufbau", "specific": "spezifisch", "taper": "Tapering"}


def hm(minutes: float) -> str:
    return f"{int(minutes) // 60}:{int(minutes) % 60:02d}"


def main() -> None:
    args = [a for a in sys.argv[1:] if a != "--steps"]
    if not args:
        for name, example in EXAMPLES.items():
            print(f"{name:20} {example.title}")
        return
    example = EXAMPLES[args[0]]
    rules = Rules.load()
    season = build_frame(example.goal, example.profile, rules, example.start)
    print(f"{example.title}\nRegelwerk {season.rules_version}, {len(season.weeks)} Wochen\n")
    for week in season.weeks:
        parts = ", ".join(
            f"{text.MODALITIES[m]} {hm(v)}" for m, v in sorted(week.modality_minutes().items(), key=lambda kv: -kv[1])
        )
        marks = ("  Entlastung" if week.recovery else "") + ("  Wettkampf" if week.race_day else "")
        notes = f"  [{', '.join(week.notes)}]" if week.notes else ""
        head = f"{week.index + 1:>3}  {week.start:%d.%m.}  {PHASES[week.phase.value]:10}  {hm(week.minutes):>5}"
        print(f"{head}  {parts}{marks}{notes}")

    chosen = [int(a) for a in args[1:]] or [1, 2]
    plans = walk(example, rules)
    for number in chosen:
        plan = plans[number - 1]
        week = plan.frame
        zones = plan.zones().shares()
        print(
            f"\nWoche {number} ab {week.start:%d.%m.%Y}, {PHASES[week.phase.value]}: "
            f"{hm(sum(s.minutes for s in plan.sessions if s.kind.value != 'strength'))} h Ausdauer, "
            f"Verteilung {zones.low:.0%} / {zones.mid:.0%} / {zones.high:.0%}"
        )
        for s in plan.sessions:
            tags = f" ({', '.join(s.tags)})" if s.tags else ""
            print(f"  {DAYS[s.day.weekday()]}  {hm(s.minutes)}  {text.title(s)}{tags}")
            if "--steps" in sys.argv and s.kind.value != "strength":
                for line in text.lines(build_workout(s, MADE_UP, rules)):
                    print(f"              {line}")
        if plan.notes:
            print(f"  Hinweise: {', '.join(plan.notes)}")


if __name__ == "__main__":
    main()
