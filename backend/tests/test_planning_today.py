"""The suggestion for today: the athlete's own impression first, a low HRV alone changes nothing."""

from __future__ import annotations

import unittest
from datetime import date, timedelta

from app.services.planning import Kind, Readiness, Rules, hrv_range, suggest_today
from tests.planning_examples import EXAMPLES, walk

IN_RANGE = {"hrv_week_mean": 60.0, "hrv_range": (55.0, 65.0)}
BELOW = {"hrv_week_mean": 50.0, "hrv_range": (55.0, 65.0)}


class TodayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.rules = Rules.load()
        cls.plan = walk(EXAMPLES["triathlon_winter"], cls.rules)[17]
        hard = [s for s in cls.plan.sessions if s.hard]
        cls.hard_day = hard[0].day
        easy_days = {s.day for s in cls.plan.sessions if s.kind is not Kind.STRENGTH} - {s.day for s in hard}
        cls.easy_day = min(easy_days)
        cls.free_day = next(
            cls.plan.frame.start + timedelta(days=d)
            for d in range(7)
            if all(s.day != cls.plan.frame.start + timedelta(days=d) for s in cls.plan.sessions)
        )

    def suggest(self, day: date, **readiness):
        return suggest_today(self.plan, day, Readiness(**readiness), self.rules)

    def test_decisions_on_a_hard_day(self) -> None:
        table = [
            # feeling, HRV, action, note
            (5, IN_RANGE, "keep", None),
            (4, IN_RANGE, "keep", None),
            (3, IN_RANGE, "keep", None),
            (None, IN_RANGE, "keep", None),
            (2, IN_RANGE, "easier", "feeling_low"),
            (1, IN_RANGE, "rest", "feeling_very_low"),
            (5, BELOW, "keep", "hrv_low_feeling_good"),
            (4, BELOW, "keep", "hrv_low_feeling_good"),
            (3, BELOW, "easier", "hrv_low_feeling_middling"),
            (None, BELOW, "easier", "hrv_low_feeling_missing"),
            (2, BELOW, "easier", "feeling_low"),
            (1, BELOW, "rest", "feeling_very_low"),
        ]
        for feeling, hrv, action, note in table:
            with self.subTest(feeling=feeling, hrv=hrv):
                got = self.suggest(self.hard_day, feeling=feeling, **hrv)
                self.assertEqual(got.action, action)
                self.assertTrue(got.session.hard)
                if note:
                    self.assertIn(note, got.notes)
                    self.assertEqual(got.why, ("today_readiness",))
                else:
                    self.assertEqual(got.notes, ())

    def test_easier_keeps_the_sport_and_drops_the_intensity(self) -> None:
        got = self.suggest(self.hard_day, feeling=2, **IN_RANGE)
        self.assertEqual(got.replacement.modality, got.session.modality)
        self.assertEqual(got.replacement.day, got.session.day)
        self.assertIs(got.replacement.kind, Kind.EASY)
        self.assertEqual(got.replacement.zones.total, got.replacement.minutes)
        self.assertEqual(got.replacement.zones.mid + got.replacement.zones.high, 0)
        self.assertLessEqual(got.replacement.minutes, got.session.minutes)
        self.assertLessEqual(got.replacement.minutes, self.rules.modality(got.session.modality)["typical"])
        self.assertTrue(set(got.replacement.why) <= self.rules.rule_ids())

    def test_an_easy_day_stays_unless_the_athlete_feels_very_bad(self) -> None:
        self.assertEqual(self.suggest(self.easy_day, feeling=3, **BELOW).action, "keep")
        low = self.suggest(self.easy_day, feeling=2, **IN_RANGE)
        self.assertEqual((low.action, low.notes), ("keep", ("feeling_low_easy_day",)))
        self.assertEqual(self.suggest(self.easy_day, feeling=1, **IN_RANGE).action, "rest")

    def test_nothing_planned(self) -> None:
        got = self.suggest(self.free_day, feeling=1, **BELOW)
        self.assertEqual((got.action, got.session, got.replacement), ("none", None, None))

    def test_without_a_baseline_only_the_feeling_counts(self) -> None:
        got = self.suggest(self.hard_day, feeling=None, hrv_week_mean=20.0, hrv_range=None)
        self.assertEqual(got.action, "keep")
        self.assertIn("hrv_no_baseline", got.notes)
        self.assertEqual(self.suggest(self.hard_day, feeling=2).action, "easier")

    def test_the_plan_is_not_changed(self) -> None:
        before = self.plan.sessions
        self.suggest(self.hard_day, feeling=1, **BELOW)
        self.assertEqual(self.plan.sessions, before)


class HrvRangeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rules = Rules.load()

    def test_too_few_nights_give_no_range(self) -> None:
        self.assertIsNone(hrv_range([60.0] * 13, self.rules))
        self.assertIsNotNone(hrv_range([60.0] * 14, self.rules))

    def test_range_is_mean_plus_minus_half_a_standard_deviation(self) -> None:
        nights = [50.0, 70.0] * 14
        low, high = hrv_range(nights, self.rules)
        self.assertAlmostEqual(low, 55.0)
        self.assertAlmostEqual(high, 65.0)


if __name__ == "__main__":
    unittest.main()
