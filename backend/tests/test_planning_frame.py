"""The season frame: phases, hours and which sport carries what."""

from __future__ import annotations

import unittest
from datetime import date, timedelta

from app.services.planning import Discipline, Goal, Means, Modality, Phase, Profile, Rules, build_frame, monday
from tests.planning_examples import EXAMPLES
from tests.planning_random import random_examples

ORDER = [Phase.GENERAL, Phase.BUILD, Phase.SPECIFIC, Phase.TAPER]
XC = {Modality.XC_CLASSIC, Modality.XC_SKATE}


def month_of(week) -> int:
    return (week.start + timedelta(days=3)).month


class FrameExamplesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.rules = Rules.load()
        cls.seasons = {name: build_frame(e.goal, e.profile, cls.rules, e.start) for name, e in EXAMPLES.items()}

    def test_weeks_run_from_start_to_race(self) -> None:
        for name, example in EXAMPLES.items():
            weeks = self.seasons[name].weeks
            self.assertEqual(weeks[0].start, monday(example.start), name)
            self.assertEqual(weeks[-1].start, monday(example.goal.day), name)
            self.assertEqual([w.index for w in weeks], list(range(len(weeks))), name)
            self.assertEqual([w.race_day for w in weeks[:-1]], [None] * (len(weeks) - 1), name)
            self.assertEqual(weeks[-1].race_day, example.goal.day, name)
            self.assertEqual(self.seasons[name].rules_version, "1.1")

    def test_triathlon_phases_are_counted_back_from_the_race(self) -> None:
        phases = [w.phase for w in self.seasons["triathlon_winter"].weeks]
        self.assertEqual(len(phases), 29)
        self.assertEqual(phases, [Phase.GENERAL] * 13 + [Phase.BUILD] * 8 + [Phase.SPECIFIC] * 6 + [Phase.TAPER] * 2)

    def test_triathlon_hours_rise_to_the_peak(self) -> None:
        weeks = self.seasons["triathlon_winter"].weeks
        self.assertAlmostEqual(weeks[0].minutes, 300, delta=3)
        first_specific = next(w for w in weeks if w.phase is Phase.SPECIFIC)
        self.assertAlmostEqual(first_specific.minutes, 540, delta=3)
        self.assertEqual(max(w.minutes for w in weeks), first_specific.minutes)

    def test_triathlon_skis_in_winter_only(self) -> None:
        weeks = self.seasons["triathlon_winter"].weeks
        # Skiing counts as general training for running and cycling: it has its place in the general part
        winter = [w for w in weeks if month_of(w) in (12, 1, 2, 3) and w.phase is Phase.GENERAL]
        later = [w for w in weeks if month_of(w) not in (12, 1, 2, 3)]
        self.assertEqual(len(winter), 13)
        self.assertTrue(later)
        for week in winter:
            by = week.modality_minutes()
            skiing = sum(v for m, v in by.items() if m in XC)
            self.assertGreaterEqual(skiing, 45, week.start)
            # Never more than the rule allows of bike and run together, and swimming is untouched
            self.assertLessEqual(skiing, 0.30 * week.minutes, week.start)
            self.assertAlmostEqual(by[Modality.SWIM], 0.20 * week.minutes, delta=2)
            self.assertIn("substituted", week.notes)
            # Classic was limited to one session a week
            self.assertLessEqual(by.get(Modality.XC_CLASSIC, 0), self.rules.modality(Modality.XC_CLASSIC)["easy_max"])
        for week in later:
            self.assertFalse(XC & week.modality_minutes().keys(), week.start)

    def test_cycling_goal_without_a_bike_in_winter(self) -> None:
        weeks = self.seasons["gran_fondo"].weeks
        winter = [w for w in weeks if "specific_unavailable:bike" in w.notes]
        self.assertTrue(winter)
        for week in winter:
            by = week.modality_minutes()
            self.assertNotIn(Modality.BIKE, by)
            self.assertTrue(XC & by.keys(), week.start)
            self.assertIn(month_of(week), (12, 1, 2, 3))
        last = self.seasons["gran_fondo"].weeks[-1]
        self.assertEqual(set(last.modality_minutes()), {Modality.BIKE})

    def test_ski_goal_in_summer_is_carried_by_running_and_cycling(self) -> None:
        weeks = self.seasons["ski_marathon"].weeks
        summer = [w for w in weeks if month_of(w) in (6, 7, 8, 9)]
        self.assertTrue(summer)
        for week in summer:
            self.assertFalse(XC & week.modality_minutes().keys(), week.start)
            self.assertIn("specific_unavailable:xc", week.notes)
        self.assertTrue(XC >= set(weeks[-1].modality_minutes()))

    def test_recovery_weeks(self) -> None:
        weeks = self.seasons["marathon_with_bike"].weeks
        full = [w for w in weeks if w.phase is not Phase.TAPER]
        for position, week in enumerate(full):
            expected = position % 4 == 3 and position != len(full) - 1
            self.assertEqual(week.recovery, expected, week.start)
            if week.recovery:
                self.assertAlmostEqual(week.minutes / full[position - 1].minutes, 0.75, delta=0.03)
                self.assertIn("progression_recovery_week", week.why)

    def test_taper_cuts_41_to_60_percent(self) -> None:
        for name, season in self.seasons.items():
            peak = max(w.minutes for w in season.weeks)
            race_week = season.weeks[-1]
            self.assertIs(race_week.phase, Phase.TAPER, name)
            self.assertTrue(0.40 <= race_week.minutes / peak <= 0.59, (name, race_week.minutes, peak))
            self.assertIn("taper_volume", race_week.why)
            self.assertEqual(race_week.strength_sessions, 0, name)


class FrameRulesTest(unittest.TestCase):
    """What must hold for any goal, any days and any choice of means."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.rules = Rules.load()
        cls.examples = list(EXAMPLES.values()) + random_examples(cls.rules, 150, seed=4117)
        cls.seasons = [(e, build_frame(e.goal, e.profile, cls.rules, e.start)) for e in cls.examples]

    def test_phases_never_go_back(self) -> None:
        for example, season in self.seasons:
            positions = [ORDER.index(w.phase) for w in season.weeks]
            self.assertEqual(positions, sorted(positions), example.title)
            fmt = self.rules.format(example.goal.sport, example.goal.format)
            taper = sum(1 for w in season.weeks if w.phase is Phase.TAPER)
            self.assertEqual(taper, min(fmt.taper_weeks, len(season.weeks)), example.title)

    def test_no_week_rises_more_than_a_tenth(self) -> None:
        for example, season in self.seasons:
            level, steps = None, 0
            for week in season.weeks:
                if week.phase is Phase.TAPER or week.recovery:
                    continue
                steps += 1
                # Weeks in which a limit of the athlete's cut minutes away are no measure for the ones after
                if any(n.startswith(("shortened:", "dropped:")) for n in week.notes):
                    continue
                if level is not None:
                    self.assertLessEqual(week.minutes, level * 1.10**steps + 3, (example.title, week.start))
                level, steps = max(level or 0, week.minutes), 0

    def test_a_discipline_that_pauses_gives_its_time_to_the_others(self) -> None:
        # Triathlon with a pool only from April to October: winter weeks keep their hours
        pool = Means(Modality.SWIM, months=frozenset({4, 5, 6, 7, 8, 9, 10}))
        profile = Profile(6, 9, (0, 1, 3, 5, 6), 5, means=(pool, Means(Modality.BIKE), Means(Modality.RUN)))
        season = build_frame(Goal("triathlon", "olympic", date(2027, 7, 11)), profile, self.rules, date(2027, 1, 4))
        winter = [w for w in season.weeks if "dropped:swim" in w.notes]
        self.assertEqual({month_of(w) for w in winter}, {1, 2, 3})
        self.assertAlmostEqual(season.weeks[0].minutes, 360, delta=3)
        for week in winter:
            self.assertEqual(set(week.allocation), {Discipline.BIKE, Discipline.RUN})
            by = week.modality_minutes()
            self.assertAlmostEqual(by[Modality.BIKE] / week.minutes, 0.45 / 0.80, delta=0.01)
        back = next(w for w in season.weeks if month_of(w) == 4)
        self.assertAlmostEqual(back.modality_minutes()[Modality.SWIM] / back.minutes, 0.20, delta=0.01)

    def test_hours_stay_between_now_and_peak(self) -> None:
        for example, season in self.seasons:
            top = max(example.profile.hours_now, example.profile.hours_peak) * 60
            for week in season.weeks:
                self.assertLessEqual(week.minutes, top + 3, (example.title, week.start))

    def test_only_means_the_athlete_has_and_only_in_their_months(self) -> None:
        for example, season in self.seasons:
            for week in season.weeks:
                allowed = {m.modality for m in example.profile.means if m.available(month_of(week))}
                self.assertTrue(set(week.modality_minutes()) <= allowed, (example.title, week.start))
                self.assertNotIn(Modality.STRENGTH, week.modality_minutes())

    def test_swimming_is_never_replaced_and_replaces_nothing(self) -> None:
        for example, season in self.seasons:
            for week in season.weeks:
                for discipline, by in week.allocation.items():
                    if discipline is Discipline.SWIM:
                        self.assertEqual(set(by), {Modality.SWIM}, (example.title, week.start))
                    else:
                        self.assertNotIn(Modality.SWIM, by, (example.title, week.start))

    def test_other_sports_stay_within_their_share(self) -> None:
        for example, season in self.seasons:
            for week in season.weeks:
                for discipline, by in week.allocation.items():
                    if {f"specific_unavailable:{discipline.value}", f"shortened:{discipline.value}"} & set(week.notes):
                        continue
                    total = sum(by.values())
                    other = sum(v for m, v in by.items() if self.rules.transfer_class(discipline, m) != "specific")
                    general = sum(v for m, v in by.items() if self.rules.transfer_class(discipline, m) == "general")
                    where = (example.title, week.start, discipline)
                    self.assertLessEqual(other, self.rules.cap("total", week.phase) * week.tid.low * total + 2, where)
                    self.assertLessEqual(
                        general, self.rules.cap("general", week.phase) * week.tid.low * total + 2, where
                    )
                    if week.phase is Phase.TAPER:
                        self.assertEqual(other, 0, where)

    def test_a_limit_of_sessions_limits_the_minutes(self) -> None:
        for example, season in self.seasons:
            fmt = self.rules.format(example.goal.sport, example.goal.format)
            own = {m for d in fmt.weights for m in self.rules.specific(d)}
            for means in example.profile.means:
                if means.max_sessions is None or means.modality is Modality.STRENGTH:
                    continue
                info = self.rules.modality(means.modality)
                # One of the goal's own means may have long sessions, any other only easy ones
                longest = max(info["long_cap"], info["easy_max"]) if means.modality in own else info["easy_max"]
                for week in season.weeks:
                    got = week.modality_minutes().get(means.modality, 0)
                    where = (example.title, week.start, means.modality)
                    self.assertLessEqual(got, means.max_sessions * longest + 1, where)

    def test_reasons_exist(self) -> None:
        for example, season in self.seasons:
            for week in season.weeks:
                self.assertTrue(week.why, example.title)
                self.assertTrue(set(week.why) <= self.rules.rule_ids(), (example.title, week.why))

    def test_strength_only_if_wanted(self) -> None:
        for example, season in self.seasons:
            wanted = any(m.modality is Modality.STRENGTH for m in example.profile.means)
            for week in season.weeks:
                if not wanted or week.race_day:
                    self.assertEqual(week.strength_sessions, 0, example.title)
                else:
                    self.assertEqual(week.strength_sessions, self.rules["strength"]["sessions"][week.phase.value])


class FrameEdgesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rules = Rules.load()
        self.profile = Profile(hours_now=4, hours_peak=6, days=(1, 3, 5), long_day=5, means=(Means(Modality.RUN),))

    def test_goal_before_start(self) -> None:
        with self.assertRaises(ValueError):
            build_frame(Goal("running", "10k", date(2027, 3, 1)), self.profile, self.rules, date(2027, 3, 20))

    def test_race_this_week_is_one_taper_week(self) -> None:
        season = build_frame(Goal("running", "10k", date(2027, 3, 21)), self.profile, self.rules, date(2027, 3, 16))
        self.assertEqual([w.phase for w in season.weeks], [Phase.TAPER])
        self.assertEqual(season.weeks[0].race_day, date(2027, 3, 21))

    def test_short_season_has_no_general_part(self) -> None:
        season = build_frame(Goal("running", "half", date(2027, 5, 9)), self.profile, self.rules, date(2027, 3, 1))
        phases = [w.phase for w in season.weeks]
        self.assertEqual(phases, [Phase.BUILD] * 2 + [Phase.SPECIFIC] * 6 + [Phase.TAPER] * 2)

    def test_peak_below_now_does_not_raise_hours(self) -> None:
        profile = Profile(hours_now=8, hours_peak=5, days=(1, 3, 5), long_day=5, means=(Means(Modality.RUN),))
        season = build_frame(Goal("running", "marathon", date(2027, 10, 3)), profile, self.rules, date(2027, 5, 3))
        self.assertLessEqual(max(w.minutes for w in season.weeks), 300)

    def test_discipline_nobody_can_train_is_dropped_and_said_so(self) -> None:
        # A triathlon without any way to swim: the swim part cannot be replaced by anything
        profile = Profile(4, 6, (1, 3, 5), 5, means=(Means(Modality.RUN), Means(Modality.BIKE)))
        season = build_frame(Goal("triathlon", "sprint", date(2027, 6, 6)), profile, self.rules, date(2027, 3, 1))
        for week in season.weeks:
            self.assertIn("dropped:swim", week.notes)
            self.assertNotIn(Discipline.SWIM, week.allocation)
        self.assertAlmostEqual(season.weeks[0].minutes, 240, delta=3)

    def test_nothing_trainable_gives_empty_weeks(self) -> None:
        profile = Profile(4, 6, (1, 3, 5), 5, means=(Means(Modality.SWIM), Means(Modality.STRENGTH)))
        season = build_frame(Goal("running", "10k", date(2027, 6, 6)), profile, self.rules, date(2027, 3, 1))
        for week in season.weeks:
            self.assertEqual(week.minutes, 0)
            self.assertIn("dropped:run", week.notes)

    def test_profile_is_checked(self) -> None:
        with self.assertRaises(ValueError):
            Profile(4, 6, (), 5, means=(Means(Modality.RUN),))
        with self.assertRaises(ValueError):
            Profile(4, 6, (1, 7), 5, means=(Means(Modality.RUN),))
        with self.assertRaises(ValueError):
            Profile(0, 6, (1,), 1, means=(Means(Modality.RUN),))
        with self.assertRaises(ValueError):
            Profile(4, 6, (1,), 1, means=())


if __name__ == "__main__":
    unittest.main()
