"""The sessions of a week: what must hold for any goal, any days and any choice of means."""

from __future__ import annotations

import math
import unittest
from collections import Counter
from datetime import date, timedelta

from app.services.planning import (
    Discipline,
    Goal,
    History,
    Kind,
    Means,
    Modality,
    Phase,
    Profile,
    Rules,
    build_frame,
    build_week,
)
from tests.planning_examples import EXAMPLES, walk, walk_with_history
from tests.planning_random import random_examples

RUNS = (Modality.RUN, Modality.TRAIL)


def endurance(plan) -> list:
    return [s for s in plan.sessions if s.kind is not Kind.STRENGTH]


def noted(plan, prefix: str) -> int:
    """Minutes that notes of this kind speak of, such as left_out:run:12."""
    return sum(int(n.rsplit(":", 1)[1]) for n in plan.notes if n.startswith(prefix + ":"))


def planned_minutes(history, plan) -> float:
    """What the week was planned for: the frame, or less if the last weeks were far below it."""
    if "scaled_to_history" not in plan.notes:
        return plan.frame.minutes
    return max(max(history.recent_week_hours) * 60 * 1.10, 0.5 * plan.frame.minutes)


class WeekRulesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.rules = Rules.load()
        cls.examples = list(EXAMPLES.values()) + random_examples(cls.rules, 150, seed=20261221)
        cls.walks = [(e, walk_with_history(e, cls.rules)) for e in cls.examples]

    def weeks(self):
        for example, pairs in self.walks:
            for history, plan in pairs:
                yield example, history, plan

    def test_there_is_something_to_test(self) -> None:
        plans = [plan for _, _, plan in self.weeks()]
        self.assertGreater(len(plans), 2000)
        self.assertGreater(sum(1 for p in plans if p.sessions), 0.95 * len(plans))
        kinds = Counter(s.kind for p in plans for s in p.sessions)
        # Side races are tested with the blocks (test_planning_blocks.py)
        for kind in set(Kind) - {Kind.RACE}:
            self.assertGreater(kinds[kind], 500, kind)

    def test_only_on_days_the_athlete_has(self) -> None:
        for example, _, plan in self.weeks():
            for session in plan.sessions:
                where = (example.title, session.day)
                self.assertIn(session.day.weekday(), example.profile.days, where)
                self.assertEqual(session.day - timedelta(days=session.day.weekday()), plan.frame.start, where)

    def test_nothing_on_or_after_race_day_and_the_day_before_is_free(self) -> None:
        for example, _, plan in self.weeks():
            race = plan.frame.race_day
            if race is None:
                continue
            for session in plan.sessions:
                self.assertLess(session.day, race - timedelta(days=1), example.title)
                self.assertNotIn(session.kind, (Kind.LONG, Kind.STRENGTH), example.title)
                if session.kind is Kind.EASY:
                    self.assertLessEqual(session.minutes, self.rules.modality(session.modality)["typical"])

    def test_at_most_two_sessions_a_day_and_no_sport_twice(self) -> None:
        for example, _, plan in self.weeks():
            per_day = Counter(s.day for s in endurance(plan))
            self.assertLessEqual(max(per_day.values(), default=0), self.rules["sessions"]["max_per_day"], example.title)
            twice = Counter((s.day, s.modality) for s in plan.sessions)
            self.assertLessEqual(max(twice.values(), default=0), 1, (example.title, plan.frame.start))
            # Trail and road are both running, classic and skating both skiing: one of each a day
            runs = Counter(s.day for s in plan.sessions if s.modality in RUNS)
            skis = Counter(s.day for s in plan.sessions if s.modality in (Modality.XC_CLASSIC, Modality.XC_SKATE))
            self.assertLessEqual(max(runs.values(), default=0), 1, (example.title, plan.frame.start))
            self.assertLessEqual(max(skis.values(), default=0), 1, (example.title, plan.frame.start))

    def test_never_two_hard_days_in_a_row(self) -> None:
        for example, pairs in self.walks:
            hard = sorted({day for _, plan in pairs for day in plan.hard_days()})
            for first, second in zip(hard, hard[1:], strict=False):
                self.assertGreater((second - first).days, 1, (example.title, first))

    def test_at_most_three_hard_days_and_two_at_low_volume(self) -> None:
        limits = self.rules["hard_days"]
        for example, history, plan in self.weeks():
            hard_days = len(plan.hard_days())
            self.assertLessEqual(hard_days, limits["max_default"], example.title)
            full_week = planned_minutes(history, plan) / plan.frame.volume_factor
            if full_week / 60 < limits["low_volume_below_hours"] - 0.05:
                self.assertLessEqual(hard_days, limits["max_low_volume"], (example.title, plan.frame.start))

    def test_single_sport_has_one_hard_session_a_day(self) -> None:
        for example, _, plan in self.weeks():
            if len(plan.frame.allocation) == 1:
                per_day = Counter(s.day for s in plan.sessions if s.hard)
                self.assertLessEqual(max(per_day.values(), default=0), 1, (example.title, plan.frame.start))

    def test_no_run_more_than_a_tenth_longer_than_the_longest_of_the_last_30_days(self) -> None:
        for example, history, plan in self.weeks():
            longest = history.longest_run_min_30d
            limit = math.floor(longest * 1.10) if longest else self.rules["run"]["unknown_history_cap_min"]
            for session in plan.sessions:
                if session.modality in RUNS:
                    self.assertLessEqual(session.minutes, limit, (example.title, session.day))
            has_runs = any(s.modality in RUNS for s in plan.sessions)
            self.assertEqual("run_history_unknown" in plan.notes and has_runs, has_runs and not longest, example.title)

    def test_a_week_is_never_more_than_a_tenth_above_the_last_ones(self) -> None:
        scaled = 0
        for example, history, plan in self.weeks():
            if not history.recent_week_hours or plan.frame.phase is Phase.TAPER:
                self.assertNotIn("scaled_to_history", plan.notes)
                continue
            # After next to nothing the way back starts at half the planned week
            most = max(max(history.recent_week_hours) * 60 * 1.10, 0.5 * plan.frame.minutes)
            total = sum(s.minutes for s in endurance(plan))
            # Rounding to five minutes may add a little to each session
            where = (example.title, plan.frame.start)
            self.assertLessEqual(total, most + 2.5 * len(endurance(plan)) + 1, where)
            self.assertEqual("scaled_to_history" in plan.notes, plan.frame.minutes > most, where)
            scaled += "scaled_to_history" in plan.notes
        self.assertGreater(scaled, 50)

    def test_minutes_add_up_to_the_frame(self) -> None:
        for example, history, plan in self.weeks():
            sessions = endurance(plan)
            if not sessions:
                continue
            planned = planned_minutes(history, plan)
            total = sum(s.minutes for s in sessions)
            slack = 2.5 * len(sessions) + 5 * len(plan.frame.modality_minutes()) + 6
            where = (example.title, plan.frame.start, plan.notes)
            self.assertLessEqual(total, planned + slack, where)
            # What is missing was left out for a reason, and the notes say how much
            self.assertGreaterEqual(total, planned - noted(plan, "left_out") - slack, where)

    def test_zones_match_the_sessions(self) -> None:
        for example, _, plan in self.weeks():
            for s in plan.sessions:
                where = (example.title, s.day, s.kind)
                if s.kind is Kind.STRENGTH:
                    self.assertEqual(s.zones.total, 0, where)
                    self.assertEqual(s.minutes, self.rules["strength"]["minutes"], where)
                    continue
                self.assertAlmostEqual(s.zones.total, s.minutes, msg=where)
                work = s.reps * s.rep_minutes
                if s.kind is Kind.INTERVALS:
                    self.assertEqual((s.zones.mid, s.zones.high), (0, work), where)
                    self.assertTrue(3 <= s.rep_minutes <= 5 and s.reps >= 1, where)
                elif s.kind is Kind.THRESHOLD:
                    self.assertEqual((s.zones.mid, s.zones.high), (work, 0), where)
                    self.assertTrue(8 <= s.rep_minutes <= 15 and s.reps >= 1, where)
                else:
                    self.assertEqual((s.zones.mid, s.zones.high, s.reps), (0, 0, 0), where)
                if s.hard:
                    self.assertGreater(s.zones.low, 0, where)
                    self.assertLessEqual(work, self.rules["sessions"]["max_mid_work"] + 1, where)

    def test_distribution_is_met_unless_a_note_says_why_not(self) -> None:
        for example, history, plan in self.weeks():
            total = sum(s.minutes for s in endurance(plan))
            if total < 120:
                continue
            planned, want = planned_minutes(history, plan), plan.frame.tid
            done = plan.zones()
            where = (example.title, plan.frame.start, plan.notes)
            self.assertGreaterEqual(done.low / total, 0.70, where)
            # Never more hard work than asked for, beyond the rounding of a repetition in each session
            rounding = 2 + sum(1 for s in plan.sessions if s.hard)
            self.assertLessEqual(done.mid, want.mid * planned + rounding, where)
            self.assertLessEqual(done.high, want.high * planned + rounding, where)
            # And not less, unless a note says how much is missing; of minutes left out the hard part goes too
            asked = (want.mid + want.high) * (planned - noted(plan, "left_out"))
            self.assertGreaterEqual(done.mid + done.high, asked - noted(plan, "hard_short") - 8, where)

    def test_only_means_the_athlete_has_and_within_their_limits(self) -> None:
        for example, _, plan in self.weeks():
            month = (plan.frame.start + timedelta(days=3)).month
            allowed = {m.modality: m for m in example.profile.means if m.available(month)}
            counts = Counter(s.modality for s in plan.sessions)
            for modality, count in counts.items():
                where = (example.title, plan.frame.start, modality)
                self.assertIn(modality, allowed, where)
                if allowed[modality].max_sessions is not None and modality is not Modality.STRENGTH:
                    self.assertLessEqual(count, allowed[modality].max_sessions, where)

    def test_hard_work_stays_in_the_goal_s_own_sports(self) -> None:
        for example, _, plan in self.weeks():
            for s in plan.sessions:
                if s.hard and f"specific_unavailable:{s.discipline.value}" not in plan.frame.notes:
                    where = (example.title, s.day)
                    self.assertEqual(self.rules.transfer_class(s.discipline, s.modality), "specific", where)

    def test_lengths_are_on_the_five_minute_grid_and_not_tiny(self) -> None:
        for example, history, plan in self.weeks():
            longest = history.longest_run_min_30d
            run_limit = math.floor(longest * 1.10) if longest else self.rules["run"]["unknown_history_cap_min"]
            for s in endurance(plan):
                where = (example.title, s.day, s.modality, s.kind, s.minutes)
                if not (s.modality in RUNS and s.minutes == run_limit):
                    self.assertEqual(s.minutes % 5, 0, where)
                self.assertGreaterEqual(s.minutes, 15, where)
                if s.kind is Kind.LONG:
                    self.assertLessEqual(s.minutes, self.rules.modality(s.modality)["long_cap"], where)
                elif not s.hard:
                    self.assertLessEqual(s.minutes, self.rules.modality(s.modality)["easy_max"], where)

    def test_strength_as_the_frame_says(self) -> None:
        for example, _, plan in self.weeks():
            strength = [s for s in plan.sessions if s.kind is Kind.STRENGTH]
            days = len({s.day for s in plan.sessions} | {s.day for s in strength})
            if plan.sessions:
                self.assertEqual(len(strength), min(plan.frame.strength_sessions, max(days, 1)), example.title)
            self.assertEqual(len({s.day for s in strength}), len(strength), example.title)

    def test_every_session_says_why(self) -> None:
        ids = self.rules.rule_ids()
        for example, _, plan in self.weeks():
            for s in plan.sessions:
                self.assertTrue(s.why, (example.title, s.day))
                self.assertTrue(set(s.why) <= ids, (example.title, s.why))
                self.assertEqual(len(s.why), len(set(s.why)))

    def test_every_rule_with_a_reason_to_show_is_used_somewhere(self) -> None:
        used = {rule for _, _, plan in self.weeks() for s in plan.sessions for rule in s.why}
        used |= {rule for _, _, plan in self.weeks() for rule in plan.frame.why}
        used.add(self.rules["today"]["rule"])
        # These two shape the plan as a whole and show on no single week or session
        # The target rules belong to the stretches of a session (test_planning_targets.py)
        # and those about blocks and side races to test_planning_blocks.py
        elsewhere = ("target_", "block_", "focus_", "side_race_")
        unused = {r for r in self.rules.rule_ids() - used if not r.startswith(elsewhere)}
        # What 1.3 added speaks about the day, not about a session; tests/test_planning_balance.py has those
        of_the_day = self.rules.rule_ids() - Rules.load("v2").rule_ids()
        self.assertEqual(unused - of_the_day, {"progression_from_actual", "rest_day"})

    def test_same_input_same_plan(self) -> None:
        for example, pairs in self.walks[:30]:
            again = walk_with_history(example, self.rules)
            self.assertEqual([plan for _, plan in pairs], [plan for _, plan in again], example.title)


class WeekExamplesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.rules = Rules.load()
        cls.plans = {name: walk(example, cls.rules) for name, example in EXAMPLES.items()}

    def test_triathlon_winter_week(self) -> None:
        plan = self.plans["triathlon_winter"][1]
        by = Counter(s.modality for s in plan.sessions)
        self.assertGreaterEqual(by[Modality.RUN], 2)
        self.assertEqual(by[Modality.XC_SKATE] + by[Modality.XC_CLASSIC], 1)
        self.assertGreaterEqual(by[Modality.SWIM], 1)
        self.assertEqual(by[Modality.STRENGTH], 2)
        for s in plan.sessions:
            if s.modality in (Modality.XC_SKATE, Modality.XC_CLASSIC):
                self.assertFalse(s.hard)
                self.assertIn("transfer_caps", s.why)
                self.assertIn(s.discipline, (Discipline.BIKE, Discipline.RUN))
            if s.modality is Modality.RUN:
                self.assertIn("run_continuity", s.why)
            if s.modality is Modality.SWIM:
                self.assertIn("transfer_swim_specific", s.why)

    def test_triathlon_specific_week_has_a_run_off_the_bike(self) -> None:
        for plan in self.plans["triathlon_winter"]:
            bricks = [s for s in plan.sessions if "brick" in s.tags]
            if plan.frame.phase is Phase.SPECIFIC:
                self.assertEqual(len(bricks), 1, plan.frame.start)
                brick = bricks[0]
                self.assertEqual((brick.modality, brick.kind), (Modality.RUN, Kind.EASY))
                self.assertIn("triathlon_brick", brick.why)
                self.assertTrue(any(s.day == brick.day and s.modality is Modality.BIKE for s in plan.sessions))
            else:
                self.assertEqual(bricks, [])

    def test_long_session_is_on_the_long_day_and_not_a_hard_day(self) -> None:
        for name, plans in self.plans.items():
            long_day = EXAMPLES[name].profile.long_day
            for plan in plans:
                longs = sorted((s for s in plan.sessions if s.kind is Kind.LONG), key=lambda s: -s.minutes)
                if not longs:
                    continue
                self.assertEqual(longs[0].day.weekday(), long_day, (name, plan.frame.start))
                self.assertNotIn(longs[0].day, plan.hard_days(), (name, plan.frame.start))

    def test_trail_weeks_name_a_downhill_session(self) -> None:
        for plan in self.plans["trail_with_bike"]:
            tagged = [s for s in plan.sessions if "downhill" in s.tags]
            trails = [s for s in plan.sessions if s.modality is Modality.TRAIL and not s.hard]
            if plan.frame.phase in (Phase.BUILD, Phase.SPECIFIC) and trails:
                self.assertEqual(len(tagged), 1, plan.frame.start)
                self.assertIn("trail_downhill", tagged[0].why)
            else:
                self.assertEqual(tagged, [])

    def test_long_run_grows_without_a_jump(self) -> None:
        longest = EXAMPLES["half_marathon"].history.longest_run_min_30d
        for plan in self.plans["half_marathon"]:
            runs = [s.minutes for s in plan.sessions if s.modality is Modality.RUN]
            if runs:
                self.assertLessEqual(max(runs), math.floor(longest * 1.10))
                longest = max(longest, max(runs))
        self.assertGreaterEqual(longest, 110)

    def test_taper_keeps_the_hard_sessions_and_cuts_the_rest(self) -> None:
        for name, plans in self.plans.items():
            before = next(p for p in reversed(plans) if p.frame.phase is not Phase.TAPER and not p.frame.recovery)
            race_week = plans[-1]
            hard_before = sum(1 for s in before.sessions if s.hard)
            hard_now = sum(1 for s in race_week.sessions if s.hard)
            self.assertGreaterEqual(hard_now, 1, name)
            self.assertLessEqual(hard_now, hard_before, name)
            minutes = sum(s.minutes for s in endurance(race_week))
            self.assertLessEqual(minutes, 0.62 * sum(s.minutes for s in endurance(before)), name)


class WeekEdgesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rules = Rules.load()
        self.goal = Goal("running", "10k", date(2027, 6, 6))
        self.profile = Profile(4, 5, (1, 3, 5), 5, means=(Means(Modality.RUN),))
        self.frame = build_frame(self.goal, self.profile, self.rules, date(2027, 3, 1)).weeks[0]

    def test_without_history_runs_are_capped_and_the_note_says_so(self) -> None:
        plan = build_week(self.frame, self.profile, self.rules)
        self.assertIn("run_history_unknown", plan.notes)
        self.assertLessEqual(max(s.minutes for s in plan.sessions), 60)

    def test_what_the_cap_cuts_off_is_named(self) -> None:
        plan = build_week(self.frame, self.profile, self.rules, History(longest_run_min_30d=30))
        self.assertLessEqual(max(s.minutes for s in plan.sessions), 33)
        self.assertEqual(len(plan.sessions), 3)
        self.assertGreater(noted(plan, "left_out:run"), 100)

    def test_much_less_done_lately_scales_the_week(self) -> None:
        plan = build_week(self.frame, self.profile, self.rules, History(120, recent_week_hours=(2.0, 1.5, 2.0)))
        self.assertIn("scaled_to_history", plan.notes)
        self.assertAlmostEqual(sum(s.minutes for s in plan.sessions), 132, delta=10)

    def test_one_day_a_week(self) -> None:
        profile = Profile(2, 2, (2,), 2, means=(Means(Modality.RUN), Means(Modality.STRENGTH)))
        frame = build_frame(self.goal, profile, self.rules, date(2027, 3, 1)).weeks[0]
        plan = build_week(frame, profile, self.rules, History(90))
        self.assertEqual({s.day.weekday() for s in plan.sessions}, {2})
        self.assertEqual(Counter(s.modality for s in plan.sessions), {Modality.RUN: 1, Modality.STRENGTH: 1})

    def test_all_seven_days_leave_one_free(self) -> None:
        profile = Profile(8, 8, tuple(range(7)), 5, means=(Means(Modality.RUN), Means(Modality.BIKE)))
        frame = build_frame(self.goal, profile, self.rules, date(2027, 3, 1)).weeks[0]
        plan = build_week(frame, profile, self.rules, History(120))
        self.assertLessEqual(len({s.day for s in plan.sessions}), 6)

    def test_race_on_monday_leaves_the_week_empty(self) -> None:
        goal = Goal("running", "10k", date(2027, 6, 7))
        frame = build_frame(goal, self.profile, self.rules, date(2027, 3, 1)).weeks[-1]
        self.assertEqual(build_week(frame, self.profile, self.rules, History(60)).sessions, ())

    def test_empty_week_stays_empty(self) -> None:
        profile = Profile(4, 5, (1, 3, 5), 5, means=(Means(Modality.SWIM),))
        frame = build_frame(self.goal, profile, self.rules, date(2027, 3, 1)).weeks[0]
        self.assertEqual(build_week(frame, profile, self.rules).sessions, ())


if __name__ == "__main__":
    unittest.main()
