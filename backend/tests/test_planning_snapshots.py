"""The example seasons and blocks, week by week, against what was looked through and kept.

A change to the rule book or the planner that moves a session shows up here. If the change is
meant, look at the new plans (scripts/plan_preview.py) and keep them:

    RENNMA_UPDATE_FIXTURES=1 python -m unittest tests.test_planning_snapshots
"""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path

from app.services.planning import Rules, WeekPlan
from tests.planning_examples import BLOCKS, EXAMPLES, walk

FIXTURES = Path(__file__).parent / "fixtures" / "planning"
UPDATE = os.environ.get("RENNMA_UPDATE_FIXTURES") == "1"


def as_data(plans: list[WeekPlan]) -> list[dict]:
    weeks = []
    for plan in plans:
        frame = plan.frame
        weeks.append(
            {
                "start": frame.start.isoformat(),
                "phase": frame.phase.value,
                "minutes": frame.minutes,
                "recovery": frame.recovery,
                "means": {m.value: v for m, v in sorted(frame.modality_minutes().items())},
                "frame_notes": list(frame.notes),
                "notes": list(plan.notes),
                "sessions": [
                    " ".join(
                        [s.day.strftime("%a"), s.modality.value, s.kind.value, str(s.minutes)]
                        + ([f"({s.name})"] if s.name else [])
                        + ([f"{s.reps}x{s.rep_minutes}"] if s.reps else [])
                        + list(s.tags)
                        + (["indoor"] if s.indoor else [])
                    )
                    for s in plan.sessions
                ],
            }
        )
    return weeks


class SnapshotTest(unittest.TestCase):
    maxDiff = None

    def test_examples_are_as_kept(self) -> None:
        rules = Rules.load()
        for name, example in (EXAMPLES | BLOCKS).items():
            with self.subTest(example=name):
                data = {"title": example.title, "rules": rules.version, "weeks": as_data(walk(example, rules))}
                path = FIXTURES / f"{name}.json"
                if UPDATE:
                    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
                self.assertTrue(path.exists(), f"{path.name} is missing; see the top of this file")
                self.assertEqual(json.loads(path.read_text(encoding="utf-8")), data)

    def test_no_fixture_without_an_example(self) -> None:
        self.assertEqual({p.stem for p in FIXTURES.glob("*.json")}, set(EXAMPLES | BLOCKS))


if __name__ == "__main__":
    unittest.main()
