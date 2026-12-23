"""Blocks without a race, side races, and the focus the app suggests."""

from __future__ import annotations

import math
import unittest
from collections import Counter
from dataclasses import replace
from datetime import date, timedelta

from app.services.planning import (
    Discipline,
    Focus,
    Kind,
    Lately,
    Modality,
    Phase,
    Readiness,
    Rules,
    SideRace,
    Thresholds,
    TrainingBlock,
    Zones,
    build_block,
    build_week,
    build_workout,
    suggest_focus,
    suggest_today,
    text,
)
from app.services.planning.watch import short_title
from tests.planning_examples import BLOCKS, EXAMPLES, walk, walk_with_history
from tests.planning_random import random_blocks, random_examples, with_side_races

RUNS = (Modality.RUN, Modality.TRAIL)


def endurance(plan) -> list:
    return [s for s in plan.sessions if s.kind is not Kind.STRENGTH]


class BlockFrameTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.rules = Rules.load()
        cls.profile = EXAMPLES["triathlon_winter"].profile

    def frame(self, focus: Focus, weeks: int = 12, **more):
        block = TrainingBlock("triathlon", focus, weeks, date(2026, 12, 28), **more)
        return build_block(block, self.profile, self.rules)

    def test_every_length_and_focus_ends_with_a_lighter_week(self) -> None:
        for focus in Focus:
            for weeks in self.rules["blocks"]["weeks"]:
                season = self.frame(focus, weeks)
                self.assertEqual(len(season.weeks), weeks)
                self.assertEqual([w.index for w in season.weeks], list(range(weeks)))
                self.assertEqual([w.recovery for w in season.weeks], [i % 4 == 3 for i in range(weeks)])
                self.assertIsNone(season.goal)
                self.assertEqual(season.block.focus, focus)
                for a, b in zip(season.weeks, season.weeks[1:], strict=False):
                    self.assertEqual((b.start - a.start).days, 7)
                for week in season.weeks:
                    self.assertIs(week.phase, Phase.GENERAL)
                    self.assertIsNone(week.race_day)
                    self.assertAlmostEqual(week.tid.total, 1.0)

    def test_threshold_and_vo2max_last_eight_weeks_with_base_in_front(self) -> None:
        for focus in (Focus.THRESHOLD, Focus.VO2MAX):
            for weeks, base in ((4, 0), (8, 0), (12, 4), (16, 8)):
                got = [w.focus for w in self.frame(focus, weeks).weeks]
                self.assertEqual(got, [Focus.BASE] * base + [focus] * (weeks - base), weeks)
            self.assertIn("block_lead_in", self.frame(focus, 12).weeks[0].why)
            self.assertNotIn("block_lead_in", self.frame(focus, 12).weeks[-1].why)

    def test_the_way_back_goes_over_into_base(self) -> None:
        weeks = self.frame(Focus.RETURN, 12).weeks
        self.assertEqual([w.focus for w in weeks], [Focus.RETURN] * 8 + [Focus.BASE] * 4)
        self.assertEqual([w.tid.low for w in weeks[:3]], [1.0, 1.0, 0.88])
        self.assertEqual([w.gentle for w in weeks[:3]], [True, True, False])

    def test_volume_follows_the_focus(self) -> None:
        now = self.profile.hours_now * 60
        base = [w.minutes for w in self.frame(Focus.BASE, 16).weeks if not w.recovery]
        self.assertAlmostEqual(base[0], now, delta=3)
        for before, after in zip(base, base[1:], strict=False):
            self.assertGreaterEqual(after, before - 2)
        self.assertLessEqual(base[-1], now * 1.3 + 3)
        for focus, share in ((Focus.THRESHOLD, 1.0), (Focus.VO2MAX, 1.0), (Focus.MAINTAIN, 0.65)):
            for week in self.frame(focus, 8).weeks:
                self.assertAlmostEqual(week.minutes, now * share * (0.75 if week.recovery else 1), delta=3)
        back = [w.minutes for w in self.frame(Focus.RETURN, 8).weeks if not w.recovery]
        self.assertAlmostEqual(back[0], now * 0.6, delta=3)
        self.assertLessEqual(back[-1], now + 3)

    def test_never_more_than_a_tenth_above_the_week_before_or_the_most_there_is_time_for(self) -> None:
        for example in random_blocks(self.rules, 200, seed=7):
            # With every means at hand all year, the minutes are the planned ones
            means = tuple(replace(m, months=None) for m in example.profile.means)
            level = 0.0
            for week in replace(example, profile=replace(example.profile, means=means)).season(self.rules).weeks:
                if week.recovery:
                    continue
                if level:
                    self.assertLessEqual(week.minutes, level * 1.10 + 4, (example.title, week.start))
                level = max(level, week.minutes)
                self.assertLessEqual(week.minutes, example.profile.hours_peak * 60 + 3, example.title)

    def test_a_block_starts_from_its_own_hours_if_it_has_some(self) -> None:
        self.assertAlmostEqual(self.frame(Focus.THRESHOLD, 4, hours=7.0).weeks[0].minutes, 420, delta=3)
        # The most the athlete has time for still counts
        self.assertAlmostEqual(self.frame(Focus.THRESHOLD, 4, hours=20.0).weeks[0].minutes, 540, delta=3)

    def test_a_start_in_the_middle_of_a_week_counts_from_its_monday(self) -> None:
        season = build_block(TrainingBlock("running", Focus.BASE, 4, date(2026, 12, 31)), self.profile, self.rules)
        self.assertEqual(season.weeks[0].start, date(2026, 12, 28))
        with self.assertRaises(ValueError):
            build_block(TrainingBlock("running", Focus.BASE, 0, date(2026, 12, 28)), self.profile, self.rules)


class BlockWeeksTest(unittest.TestCase):
    """What holds for any block, any athlete and any races on the way, also on the way to a main race."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.rules = Rules.load()
        cls.examples = list(BLOCKS.values()) + random_blocks(cls.rules, 200, seed=20261223)
        cls.examples += with_side_races(cls.rules, random_examples(cls.rules, 60, seed=99), seed=100)
        cls.walks = [(e, walk_with_history(e, cls.rules)) for e in cls.examples]

    def weeks(self):
        for example, pairs in self.walks:
            for history, plan in pairs:
                yield example, history, plan

    def near(self, example) -> dict[date, float]:
        out: dict[date, float] = {}
        for race in example.races:
            info = self.rules.side_race(race.sport, race.format)
            days = [(race.day - timedelta(days=len(info.before) - i), f) for i, f in enumerate(info.before)]
            days += [(race.day + timedelta(days=1 + i), f) for i, f in enumerate(info.after)]
            for day, factor in days:
                out[day] = min(factor, out.get(day, 1.0))
        return {d: f for d, f in out.items() if d not in {r.day for r in example.races}}

    def test_there_is_something_to_test(self) -> None:
        plans = [plan for _, _, plan in self.weeks()]
        self.assertGreater(len(plans), 2500)
        kinds = Counter(s.kind for p in plans for s in p.sessions)
        for kind in Kind:
            self.assertGreater(kinds[kind], 150, kind)
        self.assertEqual({p.frame.focus for p in plans}, {None, *Focus})

    def test_every_race_is_there_once_and_alone_on_its_day(self) -> None:
        for example, pairs in self.walks:
            first, last = pairs[0][1].frame.start, pairs[-1][1].frame.start + timedelta(days=6)
            by_day: dict[date, list] = {}
            for _, plan in pairs:
                for session in plan.sessions:
                    by_day.setdefault(session.day, []).append(session)
            wanted = [r for r in example.races if first <= r.day <= last]
            for race in wanted:
                there = by_day.get(race.day, [])
                self.assertEqual([(s.kind, s.name) for s in there], [(Kind.RACE, race.name)], (example.title, race))
                minutes = race.minutes or self.rules.side_race(race.sport, race.format).minutes
                self.assertEqual(there[0].minutes, minutes)
                self.assertAlmostEqual(there[0].zones.total, minutes)
            races = sum(s.kind is Kind.RACE for sessions in by_day.values() for s in sessions)
            self.assertEqual(races, len(wanted), example.title)

    def test_days_around_a_race_are_short_easy_and_single(self) -> None:
        for example, pairs in self.walks:
            near = self.near(example)
            per_day: Counter = Counter()
            for _, plan in pairs:
                for s in plan.sessions:
                    if s.day not in near or s.kind is Kind.RACE:
                        continue
                    where = (example.title, s.day, s.kind)
                    self.assertIs(s.kind, Kind.EASY, where)
                    self.assertGreater(near[s.day], 0, where)
                    info = self.rules.modality(s.modality)
                    most = max(near[s.day] * info["typical"], info["min"] * 0.67)
                    self.assertLessEqual(s.minutes, most + 2.5, where)
                    self.assertTrue({"side_race_taper", "side_race_recovery"} & set(s.why), where)
                    per_day[s.day] += 1
            self.assertLessEqual(max(per_day.values(), default=0), 1, example.title)

    def test_never_two_hard_days_in_a_row(self) -> None:
        for example, pairs in self.walks:
            hard = sorted({day for _, plan in pairs for day in plan.hard_days()})
            races = {r.day for r in example.races}
            for first, second in zip(hard, hard[1:], strict=False):
                if not {first, second} <= races:
                    self.assertGreater((second - first).days, 1, (example.title, first))

    def test_no_more_hard_days_than_the_focus_allows(self) -> None:
        for example, _, plan in self.weeks():
            races = sum(s.kind is Kind.RACE for s in plan.sessions)
            most = max(plan.frame.hard_limit or (self.rules["hard_days"]["max_default"],))
            self.assertLessEqual(len(plan.hard_days()), max(most, races), (example.title, plan.frame.start))

    def test_only_on_days_the_athlete_has_but_for_the_race(self) -> None:
        for example, _, plan in self.weeks():
            for s in plan.sessions:
                self.assertEqual(s.day - timedelta(days=s.day.weekday()), plan.frame.start)
                if s.kind is not Kind.RACE:
                    self.assertIn(s.day.weekday(), example.profile.days, example.title)

    def test_at_most_two_sessions_a_day_and_no_sport_twice(self) -> None:
        for example, _, plan in self.weeks():
            where = (example.title, plan.frame.start)
            self.assertLessEqual(max(Counter(s.day for s in endurance(plan)).values(), default=0), 2, where)
            twice = Counter((s.day, s.modality) for s in plan.sessions)
            self.assertLessEqual(max(twice.values(), default=0), 1, where)

    def test_runs_stay_near_the_longest_of_the_last_30_days(self) -> None:
        for example, history, plan in self.weeks():
            longest = history.longest_run_min_30d
            limit = math.floor(longest * 1.10) if longest else self.rules["run"]["unknown_history_cap_min"]
            for s in plan.sessions:
                if s.modality in RUNS and s.kind is not Kind.RACE:
                    self.assertLessEqual(s.minutes, limit, (example.title, s.day))

    def test_a_week_with_a_race_is_not_a_bigger_week(self) -> None:
        for example, _, plan in self.weeks():
            races = sum(s.minutes for s in plan.sessions if s.kind is Kind.RACE)
            beside = sum(s.minutes for s in endurance(plan)) - races
            slack = 2.5 * len(plan.sessions) + 5 * len(plan.frame.modality_minutes()) + 6
            self.assertLessEqual(beside, plan.frame.minutes + slack, (example.title, plan.frame.start))
            if races and plan.frame.minutes:
                self.assertLess(beside, plan.frame.minutes, (example.title, plan.frame.start))

    def test_most_of_the_training_is_easy(self) -> None:
        for example, _, plan in self.weeks():
            own = [s for s in endurance(plan) if s.kind is not Kind.RACE]
            total = sum(s.minutes for s in own)
            if total >= 120:
                low = sum(s.zones.low for s in own)
                self.assertGreaterEqual(low / total, 0.70, (example.title, plan.frame.start))

    def test_lengths_are_sensible(self) -> None:
        for example, _, plan in self.weeks():
            for s in endurance(plan):
                if s.kind is not Kind.RACE:
                    self.assertGreaterEqual(s.minutes, 15, (example.title, s.day, s.modality))
                    self.assertAlmostEqual(s.zones.total, s.minutes)

    def test_every_session_says_why(self) -> None:
        ids = self.rules.rule_ids()
        used = {rule for _, _, plan in self.weeks() for rule in plan.frame.why}
        for example, _, plan in self.weeks():
            for s in plan.sessions:
                self.assertTrue(s.why, (example.title, s.day))
                self.assertTrue(set(s.why) <= ids, (example.title, s.why))
                self.assertEqual(len(s.why), len(set(s.why)))
                used |= set(s.why)
        new = {r for r in ids if r.startswith(("block_", "focus_", "side_race_"))}
        # Said where a block is chosen, not on one of its weeks
        self.assertEqual(new - used, {"block_renewal", "focus_suggestion"})

    def test_the_first_weeks_back_are_only_easy(self) -> None:
        seen = 0
        for example, _, plan in self.weeks():
            if plan.frame.gentle:
                seen += 1
                kinds = {s.kind for s in plan.sessions}
                self.assertTrue(kinds <= {Kind.EASY, Kind.STRENGTH, Kind.RACE}, (example.title, kinds))
        self.assertGreater(seen, 30)

    def test_same_input_same_plan(self) -> None:
        for example, pairs in self.walks[:30]:
            again = walk_with_history(example, self.rules)
            self.assertEqual([plan for _, plan in pairs], [plan for _, plan in again], example.title)


class FocusWeeksTest(unittest.TestCase):
    """The hard work of a block is the one its name promises."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.rules = Rules.load()
        cls.plans = {name: walk(example, cls.rules) for name, example in BLOCKS.items()}

    def kinds(self, name: str, week: int) -> Counter:
        return Counter(s.kind for s in self.plans[name][week - 1].sessions)

    def test_vo2max_means_intervals_twice_a_week(self) -> None:
        for week in (1, 2, 3, 5, 6, 7):
            self.assertEqual(self.kinds("running_vo2max", week)[Kind.INTERVALS], 2, week)
            self.assertEqual(self.kinds("running_vo2max", week)[Kind.THRESHOLD], 0, week)

    def test_threshold_means_threshold_twice_a_week_after_the_base(self) -> None:
        for week in (5, 6, 7, 9, 10, 11):
            self.assertEqual(self.kinds("triathlon_threshold", week)[Kind.THRESHOLD], 2, week)
            self.assertEqual(self.kinds("triathlon_threshold", week)[Kind.INTERVALS], 0, week)

    def test_holding_form_keeps_two_hard_sessions_in_a_third_less_time(self) -> None:
        self.assertEqual(self.kinds("triathlon_maintain", 1)[Kind.INTERVALS], 2)
        total = sum(s.minutes for s in endurance(self.plans["triathlon_maintain"][0]))
        self.assertAlmostEqual(total, 5 * 60 * 0.65, delta=15)

    def test_the_way_back(self) -> None:
        for week, threshold in ((1, 0), (2, 0), (3, 1), (5, 1), (7, 1)):
            self.assertEqual(self.kinds("running_return", week)[Kind.THRESHOLD], threshold, week)
            self.assertEqual(self.kinds("running_return", week)[Kind.INTERVALS], 0, week)


class SideRaceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.rules = Rules.load()
        cls.example = EXAMPLES["triathlon_winter"]
        cls.season = cls.example.season(cls.rules)

    def week(self, number: int, *races: SideRace):
        return build_week(self.season.weeks[number - 1], self.example.profile, self.rules, None, races)

    def test_a_race_far_away_changes_nothing(self) -> None:
        race = SideRace("running", "marathon", date(2027, 6, 1))
        for number in (1, 8, 15):
            self.assertEqual(self.week(number, race), self.week(number))

    def test_the_race_in_its_own_sport(self) -> None:
        start = self.season.weeks[9].start
        for sport, key, modality, discipline in (
            ("running", "10k", Modality.RUN, Discipline.RUN),
            ("cycling", "road", Modality.BIKE, Discipline.BIKE),
            ("xc_skiing", "marathon", Modality.XC_SKATE, Discipline.XC),
            ("triathlon", "sprint", Modality.OTHER, None),
        ):
            plan = self.week(10, SideRace(sport, key, start + timedelta(days=5), "Test"))
            race = next(s for s in plan.sessions if s.kind is Kind.RACE)
            self.assertEqual((race.modality, race.discipline, race.reps), (modality, discipline, 0), sport)
            self.assertTrue(race.hard)
            self.assertIn(race.day, plan.hard_days())

    def test_expected_minutes_go_before_the_usual_ones(self) -> None:
        day = self.season.weeks[9].start + timedelta(days=5)
        plan = self.week(10, SideRace("running", "10k", day, "", 48))
        race = next(s for s in plan.sessions if s.kind is Kind.RACE)
        self.assertEqual(race.minutes, 48)
        self.assertEqual(race.zones, Zones(0, 24, 24))

    def test_it_reaches_into_the_weeks_beside_it(self) -> None:
        monday = self.season.weeks[9].start
        race = SideRace("running", "half", monday, "Montagslauf")
        self.assertIn("side_race_before", self.week(9, race).notes)
        self.assertIn("side_race_after", self.week(10, race).notes)
        self.assertNotIn(5, {s.day.weekday() for s in self.week(9, race).sessions if s.hard or s.kind is Kind.LONG})
        self.assertFalse([s for s in self.week(9, race).sessions if s.day == monday - timedelta(days=1)])

    def test_a_race_week_of_nothing_else(self) -> None:
        profile = replace(self.example.profile, days=(5, 6), long_day=5)
        frame = self.season.weeks[9]
        race = SideRace("running", "marathon", frame.start + timedelta(days=6), "Marathon")
        plan = build_week(frame, profile, self.rules, None, (race,))
        self.assertEqual([s.kind for s in plan.sessions if s.day == race.day], [Kind.RACE])
        self.assertTrue(all(s.day != race.day - timedelta(days=1) for s in plan.sessions))


class RaceElsewhereTest(unittest.TestCase):
    """A race in the suggestion for today, on the watch and in the calendar."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.rules = Rules.load()
        plans = walk(BLOCKS["triathlon_base_with_runs"], cls.rules)
        cls.plan = next(p for p in plans if any(s.kind is Kind.RACE for s in p.sessions))
        cls.race = next(s for s in cls.plan.sessions if s.kind is Kind.RACE)

    def test_a_race_is_never_made_easier(self) -> None:
        low = {"hrv_week_mean": 50.0, "hrv_range": (55.0, 65.0)}
        for feeling, action in ((None, "keep"), (4, "keep"), (2, "keep"), (1, "rest")):
            got = suggest_today(self.plan, self.race.day, Readiness(feeling=feeling, **low), self.rules)
            self.assertEqual((got.action, got.replacement), (action, None), feeling)

    def test_no_stretches_no_file_but_a_name(self) -> None:
        workout = build_workout(self.race, Thresholds(), self.rules)
        self.assertEqual(workout.blocks, ())
        self.assertEqual(text.title(self.race), f"Rennen: {self.race.name}")
        self.assertEqual(text.title(replace(self.race, name=""), "en"), "Race: Run")
        self.assertEqual(text.lines(workout), ["30 min, geschätzte Dauer"])
        self.assertEqual(short_title(self.race), "Rennen Laufen")
        self.assertEqual(short_title(replace(self.race, modality=Modality.OTHER)), "Rennen")


class SuggestionTest(unittest.TestCase):
    def suggest(self, **more):
        lately = {"today": date(2026, 12, 23), "usual_hours": 5.0, "week_hours": (5.0,) * 6, "hard_share": 0.15}
        return suggest_focus(Lately(**{**lately, **more}), Rules.load())

    def test_what_speaks_for_what(self) -> None:
        for name, lately, focus, reason in (
            ("nothing known", {"week_hours": (), "hard_share": None}, Focus.BASE, "nothing_known"),
            ("just raced", {"race_day": date(2026, 12, 13), "race_minutes": 60}, Focus.RETURN, "after_race"),
            ("raced long ago", {"race_day": date(2026, 11, 28), "race_minutes": 60}, Focus.THRESHOLD, "steady_mix"),
            ("a long race", {"race_day": date(2026, 11, 28), "race_minutes": 300}, Focus.RETURN, "after_race"),
            ("a break", {"week_hours": (5.0, 5.0, 5.0, 0.0, 1.0, 1.0)}, Focus.RETURN, "after_break"),
            ("little time", {"week_hours": (5.0, 5.0, 5.0, 3.0, 3.0, 3.0)}, Focus.MAINTAIN, "little_time"),
            ("much hard", {"hard_share": 0.4}, Focus.BASE, "much_hard"),
            ("almost all easy", {"hard_share": 0.04}, Focus.VO2MAX, "almost_all_easy"),
            ("no heart rate", {"hard_share": None}, Focus.BASE, "no_heart_rate"),
            ("in between", {}, Focus.THRESHOLD, "steady_mix"),
            ("after base", {"last_focus": Focus.BASE}, Focus.THRESHOLD, "after_base"),
            ("after threshold", {"last_focus": Focus.THRESHOLD}, Focus.VO2MAX, "after_threshold"),
            ("after vo2max", {"last_focus": Focus.VO2MAX}, Focus.BASE, "after_vo2max"),
            ("after the way back", {"last_focus": Focus.RETURN}, Focus.BASE, "after_return"),
            (
                "light on purpose",
                {"last_focus": Focus.MAINTAIN, "week_hours": (3.2,) * 6},
                Focus.BASE,
                "after_maintain",
            ),
        ):
            with self.subTest(name):
                got = self.suggest(**lately)
                self.assertEqual((got.focus, got.reason), (focus, reason))
                self.assertIn(got.weeks, Rules.load()["blocks"]["weeks"])

    def test_it_says_the_numbers_it_rests_on(self) -> None:
        self.assertEqual(self.suggest(hard_share=0.4).numbers, {"percent": 40})
        self.assertEqual(self.suggest(race_day=date(2026, 12, 13)).numbers, {"days": 10})
