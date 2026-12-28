"""The rules of the balance: night, illness, injury, cycle, what to do without a plan, and the evening."""

from __future__ import annotations

import unittest
from datetime import date, datetime, timedelta

from app.services.planning import (
    NO_LIMITS,
    Allowed,
    Around,
    Illness,
    Kind,
    Level,
    Limit,
    Means,
    Modality,
    Profile,
    Readiness,
    Rules,
    Session,
    Severity,
    SleepTimes,
    SportLimit,
    SportToday,
    Threshold,
    Thresholds,
    Trained,
    Zones,
    advise,
    bedtime,
    compare,
    days_in_row,
    illness_today,
    judge_night,
    soften,
    sports_today,
    suggest,
    swap_day,
    trained_late,
    usual_start,
)

RULES = Rules.load()
# A Monday
DAY = date(2026, 11, 23)
HOUR = 3600
IN_RANGE = {"hrv_week_mean": 60.0, "hrv_range": (55.0, 65.0)}
BELOW = {"hrv_week_mean": 50.0, "hrv_range": (55.0, 65.0)}


def on(offset: int) -> date:
    return DAY + timedelta(days=offset)


def session(kind: Kind = Kind.THRESHOLD, modality: Modality = Modality.RUN, minutes: int = 60, day: date = DAY, **more):
    zones = Zones(low=minutes - 20, mid=20) if kind in (Kind.THRESHOLD, Kind.INTERVALS) else Zones(low=minutes)
    return Session(day, modality, kind, minutes, zones, **more)


class NightTest(unittest.TestCase):
    def judge(self, sleep: float | None, pulse: int | None, nights: int = 28, usual: float = 7.5):
        sleeps = [int(usual * HOUR)] * nights
        return judge_night(int(sleep * HOUR) if sleep else None, pulse, sleeps, [48, 52] * (nights // 2), RULES)

    def test_only_both_together_make_a_poor_night(self) -> None:
        table = [
            # hours slept, resting heart rate, short, raised
            (5.5, 53, True, True),
            (5.5, 50, True, False),
            (7.5, 60, False, True),
            (7.5, 50, False, False),
            (None, 60, False, True),
            (5.5, None, True, False),
        ]
        for sleep, pulse, short, high in table:
            with self.subTest(sleep=sleep, pulse=pulse):
                night = self.judge(sleep, pulse)
                self.assertEqual((night.short, night.pulse_high, night.poor), (short, high, short and high))

    def test_far_below_the_own_nights_is_short_too(self) -> None:
        self.assertTrue(self.judge(7.0, 50, usual=9.0).short)
        self.assertFalse(self.judge(7.0, 50, usual=8.0).short)

    def test_a_steady_pulse_needs_at_least_three_beats(self) -> None:
        self.assertFalse(judge_night(None, 52, [], [50] * 20, RULES).pulse_high)
        self.assertTrue(judge_night(None, 53, [], [50] * 20, RULES).pulse_high)

    def test_with_few_nights_only_the_fixed_hours_count(self) -> None:
        night = self.judge(5.5, 90, nights=10)
        self.assertEqual((night.short, night.pulse_high, night.usual_pulse), (True, False, None))


class ReadinessTest(unittest.TestCase):
    """What a poor night and yesterday do to a hard session; HRV alone is in test_planning_today.py."""

    def test_the_own_impression_goes_first(self) -> None:
        for what, note, rule in (
            ("night_poor", "night_poor", "night_short"),
            ("hard_yesterday", "hard_yesterday", "exertion_counts"),
        ):
            for feeling, action, end in (
                (5, "keep", "feeling_good"),
                (4, "keep", "feeling_good"),
                (3, "easier", "feeling_middling"),
                (None, "easier", "feeling_missing"),
            ):
                with self.subTest(what=what, feeling=feeling):
                    got = suggest(session(), Readiness(feeling, 60.0, (55.0, 65.0), **{what: True}), RULES)
                    self.assertEqual((got.action, got.notes), (action, (f"{note}_{end}",)))
                    self.assertEqual(got.why, ("today_readiness", rule))

    def test_an_easy_session_stays_after_a_poor_night(self) -> None:
        got = suggest(session(Kind.EASY), Readiness(night_poor=True, **IN_RANGE), RULES)
        self.assertEqual((got.action, got.notes), ("keep", ()))

    def test_a_low_hrv_that_may_come_from_the_cycle_changes_nothing(self) -> None:
        got = suggest(session(), Readiness(hrv_doubtful=True, **BELOW), RULES)
        self.assertEqual((got.action, got.notes), ("keep", ("hrv_low_cycle",)))
        self.assertIn("cycle_compare", got.why)
        # Something else still counts
        got = suggest(session(), Readiness(hrv_doubtful=True, night_poor=True, **BELOW), RULES)
        self.assertEqual(got.action, "easier")


class IllnessTest(unittest.TestCase):
    def test_while_it_lasts(self) -> None:
        severe = illness_today([Illness(on(-2), Severity.SEVERE)], DAY, RULES)
        self.assertEqual((severe.limit, severe.ill, severe.days), (Limit.REST, True, 3))
        mild = illness_today([Illness(DAY, Severity.MILD)], DAY, RULES)
        self.assertEqual((mild.limit, mild.ill, mild.days), (Limit.EASY, True, 1))
        self.assertIsNone(illness_today([Illness(on(1), Severity.SEVERE)], DAY, RULES).limit)

    def test_the_severe_one_goes_first(self) -> None:
        both = [Illness(on(-5), Severity.MILD), Illness(on(-1), Severity.SEVERE)]
        found = illness_today(both, DAY, RULES)
        self.assertEqual((found.severity, found.days), (Severity.SEVERE, 6))

    def test_easy_days_afterwards(self) -> None:
        table = [
            # severity, days ill, easy days after
            (Severity.MILD, 1, 2),
            (Severity.MILD, 10, 2),
            (Severity.SEVERE, 1, 2),
            (Severity.SEVERE, 4, 4),
            (Severity.SEVERE, 20, 7),
        ]
        for severity, ill, easy in table:
            with self.subTest(severity=severity, ill=ill):
                past = [Illness(on(-ill), severity, DAY)]
                days = [illness_today(past, on(n), RULES) for n in range(12)]
                self.assertEqual([d.limit for d in days], [Limit.EASY] * easy + [None] * (12 - easy))
                self.assertFalse(any(d.ill for d in days))
                self.assertEqual(days[0].easy_until, on(easy - 1))

    def test_a_week_is_long(self) -> None:
        self.assertFalse(illness_today([Illness(on(-5), Severity.MILD)], DAY, RULES).long)
        week = illness_today([Illness(on(-6), Severity.MILD)], DAY, RULES)
        self.assertEqual((week.long, week.see_doctor), (True, True))
        self.assertTrue(illness_today([Illness(on(-7), Severity.SEVERE, DAY)], DAY, RULES).long)

    def test_what_it_does_to_a_session(self) -> None:
        severe = Readiness(5, limit=Limit.REST, ill=True, **IN_RANGE)
        mild = Readiness(5, limit=Limit.EASY, ill=True, **IN_RANGE)
        after = Readiness(5, limit=Limit.EASY, **IN_RANGE)
        self.assertEqual(suggest(session(), severe, RULES).action, "rest")
        got = suggest(session(), mild, RULES)
        self.assertEqual((got.action, got.replacement.minutes, got.replacement.kind), ("easier", 30, Kind.EASY))
        self.assertEqual(got.why, ("illness_rest",))
        got = suggest(session(), after, RULES)
        self.assertEqual((got.action, got.replacement.minutes, got.why), ("easier", 50, ("illness_return",)))
        # An easy one is only shortened while the illness lasts
        self.assertEqual(suggest(session(Kind.EASY, minutes=45), after, RULES).action, "keep")
        self.assertEqual(suggest(session(Kind.EASY, minutes=45), mild, RULES).replacement.minutes, 30)
        self.assertEqual(suggest(session(Kind.EASY, minutes=30), mild, RULES).action, "keep")
        self.assertEqual(suggest(session(Kind.STRENGTH), mild, RULES).action, "rest")

    def test_a_race_stays_but_is_warned_about(self) -> None:
        for limit, note in ((Limit.REST, "race_ill_severe"), (Limit.EASY, "race_ill")):
            got = suggest(session(Kind.RACE), Readiness(limit=limit, ill=True), RULES)
            self.assertEqual((got.action, got.notes), ("keep", (note,)))


class InjuryTest(unittest.TestCase):
    def states(self, limit: SportLimit, days: int = 20) -> list[SportToday]:
        return [sports_today([limit], on(n), RULES).get(limit.modality, SportToday()) for n in range(days)]

    def test_as_the_person_says_while_it_lasts(self) -> None:
        for level in (Allowed.NO, Allowed.EASY):
            found = sports_today([SportLimit(Modality.RUN, level, on(-3))], DAY, RULES)
            self.assertEqual(found, {Modality.RUN: SportToday(level)})
        self.assertEqual(sports_today([SportLimit(Modality.RUN, Allowed.NO, on(1))], DAY, RULES), {})

    def test_the_way_back_has_stages(self) -> None:
        states = self.states(SportLimit(Modality.RUN, Allowed.NO, on(-10), DAY))
        self.assertEqual([s.short for s in states], [True] * 7 + [False] * 13)
        self.assertEqual([s.level for s in states], [Allowed.EASY] * 14 + [Allowed.FREE] * 6)

    def test_after_a_few_days_three_easy_ones_are_enough(self) -> None:
        states = self.states(SportLimit(Modality.RUN, Allowed.NO, on(-6), DAY))
        self.assertEqual([s.level for s in states], [Allowed.EASY] * 3 + [Allowed.FREE] * 17)
        self.assertFalse(any(s.short for s in states))

    def test_clear_pain_starts_the_way_back_anew(self) -> None:
        states = self.states(SportLimit(Modality.RUN, Allowed.NO, on(-10), DAY, (on(-12), on(4))))
        self.assertEqual([s.level for s in states], [Allowed.EASY] * 19 + [Allowed.FREE])
        self.assertTrue(states[5].short and states[11].short and not states[12].short)

    def test_the_strictest_of_several_counts(self) -> None:
        found = sports_today(
            [SportLimit(Modality.RUN, Allowed.EASY, on(-3)), SportLimit(Modality.RUN, Allowed.NO, on(-1))], DAY, RULES
        )
        self.assertIs(found[Modality.RUN].level, Allowed.NO)

    PROFILE = Profile(6, 8, (0, 1, 2, 3, 4), 4, (Means(Modality.RUN), Means(Modality.SWIM), Means(Modality.BIKE)))

    def suggest(self, planned: Session, sports: dict, **readiness):
        around = Around(sports, self.PROFILE, {Modality.RUN: 60}, longest_run=70)
        return suggest(planned, Readiness(**{**IN_RANGE, **readiness}), RULES, around)

    def test_another_sport_takes_the_place(self) -> None:
        got = self.suggest(session(minutes=70), {Modality.RUN: SportToday(Allowed.NO)}, feeling=5)
        self.assertEqual((got.action, got.why, got.notes), ("replace", ("injury_sport",), ("sport_blocked",)))
        self.assertEqual((got.replacement.modality, got.replacement.minutes), (Modality.SWIM, 70))
        self.assertIs(got.replacement.kind, Kind.EASY)
        # One without any limit goes first; a ride in November is indoors
        got = self.suggest(
            session(), {Modality.RUN: SportToday(Allowed.NO), Modality.SWIM: SportToday(Allowed.EASY)}, feeling=5
        )
        self.assertEqual((got.replacement.modality, got.replacement.indoor), (Modality.BIKE, True))

    def test_nothing_left_means_rest(self) -> None:
        blocked = {m: SportToday(Allowed.NO) for m in (Modality.RUN, Modality.SWIM, Modality.BIKE)}
        got = self.suggest(session(), blocked)
        self.assertEqual((got.action, got.replacement), ("rest", None))
        got = self.suggest(session(Kind.STRENGTH, Modality.STRENGTH), {Modality.STRENGTH: SportToday(Allowed.NO)})
        self.assertEqual((got.action, got.replacement), ("rest", None))

    def test_a_run_in_place_of_a_ride_stays_as_long_as_runs_were(self) -> None:
        ride = session(Kind.LONG, Modality.BIKE, 180)
        blocked = {Modality.BIKE: SportToday(Allowed.NO), Modality.SWIM: SportToday(Allowed.NO)}
        self.assertEqual(self.suggest(ride, blocked).replacement.minutes, 75)

    def test_only_easy(self) -> None:
        easy = {Modality.RUN: SportToday(Allowed.EASY)}
        self.assertEqual(self.suggest(session(), easy, feeling=5).action, "easier")
        self.assertEqual(self.suggest(session(Kind.EASY), easy).action, "keep")
        self.assertEqual(self.suggest(session(Kind.LONG, minutes=100), easy).action, "keep")
        back = {Modality.RUN: SportToday(Allowed.EASY, returning=True, short=True)}
        got = self.suggest(session(Kind.LONG, minutes=100), back)
        self.assertEqual((got.action, got.replacement.minutes, got.why), ("easier", 30, ("injury_return",)))

    def test_form_and_other_sports_are_left_alone(self) -> None:
        ride = session(modality=Modality.BIKE)
        self.assertEqual(self.suggest(ride, {Modality.RUN: SportToday(Allowed.NO)}, feeling=4).action, "keep")

    def test_a_race_stays(self) -> None:
        got = self.suggest(session(Kind.RACE), {Modality.RUN: SportToday(Allowed.NO)})
        self.assertEqual((got.action, got.notes), ("keep", ("race_injured",)))

    def test_ill_and_injured(self) -> None:
        got = self.suggest(session(), {Modality.RUN: SportToday(Allowed.NO)}, limit=Limit.EASY, ill=True)
        self.assertEqual((got.action, got.replacement.minutes), ("replace", 30))

    def test_soften_leaves_what_is_easy_already(self) -> None:
        planned = session(Kind.EASY, minutes=40, tags=("strides",))
        self.assertIs(soften(planned, SportToday(Allowed.EASY), RULES), planned)
        self.assertEqual(soften(planned, SportToday(Allowed.EASY, True, True), RULES, usual=60).minutes, 30)


class CycleTest(unittest.TestCase):
    """HRV of 60 in the first half and 50 in the second, in cycles of 28 days."""

    def nights(self, starts: list[date], until: date, days: int = 150) -> dict[date, float]:
        out = {}
        for back in range(days):
            day = until - timedelta(days=back)
            number = min(((day - s).days for s in starts if s <= day), default=0)
            out[day] = 60.0 if number < 14 else 50.0
        return out

    def compare(self, starts: list[date], day: date = DAY, nights: dict | None = None):
        return compare(nights or self.nights(starts, day), starts, day, 7, 28, RULES)

    def test_after_three_cycles_the_same_half_is_compared(self) -> None:
        # Day 22 of the fourth cycle
        got = self.compare([on(-21 - 28 * n) for n in range(4)])
        self.assertTrue(got.by_half and not got.doubtful)
        self.assertEqual(set(got.normal), {50.0})
        self.assertEqual(set(got.week), {50.0})
        self.assertGreaterEqual(len(got.normal), 14)

    def test_the_week_only_has_nights_of_the_half_it_is_in(self) -> None:
        # Day 17: three nights of the second half
        got = self.compare([on(-16 - 28 * n) for n in range(4)])
        self.assertEqual((got.by_half, got.week), (True, (50.0,) * 3))

    def test_before_that_the_second_half_is_a_doubt(self) -> None:
        got = self.compare([on(-21), on(-49)])
        self.assertEqual((got.by_half, got.doubtful, len(got.normal)), (False, True, 28))
        self.assertFalse(self.compare([on(-9), on(-37)]).doubtful)
        # On the first days most nights of the week are still from the second half
        self.assertTrue(self.compare([on(-1), on(-29)]).doubtful)

    def test_irregular_or_unknown_is_the_usual_comparison(self) -> None:
        for starts in (
            [],
            [on(-21), on(-45), on(-80), on(-104)],  # 24, 35 and 24 days
            [on(-40), on(-68)],  # The running one is long over
        ):
            with self.subTest(starts=starts):
                got = self.compare(starts, nights=self.nights([on(-21)], DAY))
                self.assertEqual((got.by_half, got.doubtful, len(got.normal), len(got.week)), (False, False, 28, 7))

    def test_a_missing_entry_is_no_long_cycle(self) -> None:
        # The one 77 days ago was not entered
        got = self.compare([on(-21), on(-49), on(-105), on(-133), on(-161)])
        self.assertTrue(got.by_half)


KNOWN = Thresholds(heart_rate=Threshold(170), max_heart_rate=190)


class AdviceTest(unittest.TestCase):
    MEANS = (Modality.RUN, Modality.BIKE, Modality.STRENGTH)

    def past(self, *hard: int, days=range(2, 28, 3), minutes: int = 50, modality: Modality = Modality.RUN):
        """Sessions so many days ago, and hard ones as many days ago as named."""
        easy = [Trained(on(-n), modality, minutes) for n in days if n not in hard]
        return easy + [Trained(on(-n), modality, minutes, True) for n in hard]

    def advise(self, trained, sports=NO_LIMITS, known=KNOWN, means=MEANS, **readiness):
        return advise(DAY, Readiness(**{**IN_RANGE, **readiness}), trained, means, known, RULES, sports)

    def test_levels(self) -> None:
        table = [
            # readiness, hard so many days ago, level, note
            ({"feeling": 5}, (5,), Level.HARD, None),
            ({"feeling": 3}, (3,), Level.HARD, None),
            ({}, (), Level.HARD, None),
            ({"feeling": 5}, (2,), Level.STEADY, "hard_just_now"),
            ({"feeling": 5}, (1,), Level.EASY, "hard_just_now"),
            ({"feeling": 5}, (3, 6), Level.EASY, "hard_enough"),
            ({"feeling": 2}, (5,), Level.EASY, "feeling_low"),
            ({"feeling": 1}, (5,), Level.REST, "feeling_very_low"),
            (BELOW, (5,), Level.EASY, "hrv_low_feeling_missing"),
            ({"night_poor": True}, (5,), Level.EASY, "night_poor_feeling_missing"),
            ({"hrv_week_mean": None, "hrv_range": None}, (5,), Level.STEADY, "form_unknown"),
            ({"hrv_doubtful": True}, (5,), Level.STEADY, "form_unknown"),
            ({"limit": Limit.REST, "ill": True, "feeling": 5}, (), Level.REST, "ill_severe"),
            ({"limit": Limit.EASY, "ill": True, "feeling": 5}, (), Level.EASY, "ill_mild"),
            ({"limit": Limit.EASY, "feeling": 5}, (), Level.EASY, "after_illness"),
        ]
        for readiness, hard, level, note in table:
            with self.subTest(readiness=readiness, hard=hard):
                got = self.advise(self.past(*hard), **readiness)
                self.assertIs(got.level, level)
                self.assertTrue(note in got.notes if note else not got.notes, got.notes)

    def test_too_little_is_known(self) -> None:
        got = self.advise(self.past(days=(3, 9)), feeling=5)
        self.assertEqual((got.level, got.minutes), (Level.EASY, (20, 40)))
        self.assertIn("little_history", got.notes)
        self.assertEqual(self.advise([], feeling=5).minutes, (20, 40))

    def test_six_days_in_a_row_ask_for_rest(self) -> None:
        got = self.advise(self.past(days=range(1, 28)), feeling=5)
        self.assertEqual((got.level, got.minutes, got.notes), (Level.REST, None, ("days_in_row",)))
        self.assertEqual(days_in_row(self.past(days=(1, 2, 3, 5)), DAY), 3)

    def test_minutes_come_from_the_usual_duration(self) -> None:
        self.assertEqual(self.advise(self.past(1)).minutes, (40, 55))
        self.assertEqual(self.advise(self.past()).minutes, (35, 50))
        # Swimming has no limit against the longest run
        rides = self.past(1, minutes=120, modality=Modality.BIKE)
        self.assertEqual(self.advise(rides).minutes, (90, 135))
        self.assertIs(self.advise(rides).modality, Modality.BIKE)

    def test_a_mild_illness_keeps_it_short(self) -> None:
        self.assertEqual(self.advise(self.past(), limit=Limit.EASY, ill=True).minutes, (30, 30))
        self.assertEqual(self.advise(self.past(), limit=Limit.EASY).minutes, (40, 55))

    def test_heart_rate(self) -> None:
        # Easy ends at 90 percent of the threshold; steady at half the way from there to it
        self.assertEqual(self._pulse(self.advise(self.past(1))), (None, 153))
        self.assertEqual(self._pulse(self.advise(self.past(2))), (153, 162))
        self.assertEqual(self._pulse(self.advise(self.past())), (162, None))
        unknown = self.advise(self.past(1), known=Thresholds())
        self.assertEqual((self._pulse(unknown), unknown.effort), ((None, None), (2, 4)))
        swim = self.advise(self.past(1, modality=Modality.SWIM), means=(Modality.SWIM,))
        self.assertEqual(self._pulse(swim), (None, None))

    @staticmethod
    def _pulse(got):
        return got.pulse_from, got.pulse_to

    def test_an_injury_leaves_the_other_sports(self) -> None:
        got = self.advise(self.past(), {Modality.RUN: SportToday(Allowed.NO)}, feeling=5)
        self.assertEqual((got.level, got.modality, got.sports), (Level.HARD, Modality.BIKE, (Modality.BIKE,)))
        got = self.advise(self.past(), {Modality.RUN: SportToday(Allowed.EASY)}, feeling=5)
        self.assertEqual((got.level, got.sports), (Level.HARD, (Modality.BIKE,)))
        got = self.advise(self.past(), {Modality.RUN: SportToday(Allowed.EASY)}, means=(Modality.RUN,), feeling=5)
        self.assertEqual((got.level, got.sports, got.notes), (Level.EASY, (Modality.RUN,), ("sport_easy",)))
        both = {Modality.RUN: SportToday(Allowed.NO), Modality.BIKE: SportToday(Allowed.NO)}
        got = self.advise(self.past(), both, feeling=5)
        self.assertEqual((got.level, got.notes), (Level.REST, ("no_sport_possible",)))
        # Without an injury the sports are not named
        self.assertEqual(self.advise(self.past()).sports, ())


class SwapTest(unittest.TestCase):
    def week(self, *entries: tuple[int, Kind], **more):
        return [session(kind, day=on(n), **more) for n, kind in entries]

    def swap(self, sessions, fixed=frozenset(), today=DAY):
        return swap_day(sessions[0], sessions, fixed, today)

    def test_the_next_easy_day_that_keeps_hard_ones_apart(self) -> None:
        week = self.week((0, Kind.THRESHOLD), (1, Kind.EASY), (3, Kind.EASY), (5, Kind.INTERVALS), (6, Kind.LONG))
        self.assertEqual(self.swap(week).day, on(1))
        week = self.week((0, Kind.THRESHOLD), (1, Kind.EASY), (2, Kind.INTERVALS), (3, Kind.EASY), (4, Kind.EASY))
        self.assertEqual(self.swap(week).day, on(4))

    def test_no_day_no_swap(self) -> None:
        self.assertIsNone(self.swap(self.week((0, Kind.THRESHOLD), (2, Kind.LONG), (3, Kind.INTERVALS))))
        # The Monday after counts as well
        week = self.week((6, Kind.THRESHOLD), (7, Kind.EASY))
        self.assertIsNone(self.swap(week, today=on(6)))
        week = self.week((4, Kind.THRESHOLD), (6, Kind.EASY), (7, Kind.INTERVALS))
        self.assertIsNone(self.swap(week, today=on(4)))

    def test_what_is_fixed_or_belongs_together_stays(self) -> None:
        week = self.week((0, Kind.THRESHOLD), (2, Kind.EASY), (4, Kind.EASY))
        self.assertEqual(self.swap(week, fixed=frozenset({on(2)})).day, on(4))
        tied = [week[0], *self.week((2, Kind.EASY), tags=("brick",))]
        self.assertIsNone(self.swap(tied))


class EveningTest(unittest.TestCase):
    def nights(self, count: int, wake: tuple[int, int] = (6, 30), weekend: tuple[int, int] = (8, 0)):
        out = []
        for back in range(count):
            day = on(-back)
            hour, minute = weekend if day.weekday() >= 5 else wake
            end = datetime(day.year, day.month, day.day, hour, minute)
            out.append(SleepTimes(end - timedelta(hours=7, minutes=45), end))
        return out

    def test_bedtime_is_the_time_to_get_up_minus_the_sleep(self) -> None:
        sleeps = [int(7.5 * HOUR)] * 20
        got = bedtime(self.nights(20), sleeps, on(1), RULES)
        self.assertEqual((got.at, got.wake), (23 * 60, 6 * 60 + 30))
        # Tomorrow is a Saturday: past midnight
        got = bedtime(self.nights(20), sleeps, on(5), RULES)
        self.assertEqual((got.at, got.wake), (24 * 60 + 30, 8 * 60))

    def test_at_least_seven_hours(self) -> None:
        self.assertEqual(bedtime(self.nights(20), [5 * HOUR] * 20, on(1), RULES).at, 23 * 60 + 30)

    def test_too_few_nights(self) -> None:
        self.assertIsNone(bedtime(self.nights(6), [7 * HOUR] * 6, on(1), RULES))
        self.assertIsNone(usual_start(self.nights(6), RULES))

    def test_late_training(self) -> None:
        # 6:30 less 7:45 is 22:45
        usual = usual_start(self.nights(12), RULES)
        self.assertEqual(usual, 22 * 60 + 45)
        midnight = datetime(DAY.year, DAY.month, DAY.day)
        self.assertTrue(trained_late(midnight + timedelta(hours=19), DAY, usual, RULES))
        self.assertFalse(trained_late(midnight + timedelta(hours=18, minutes=45), DAY, usual, RULES))
        self.assertFalse(trained_late(midnight + timedelta(hours=23), DAY, None, RULES))


class RuleUseTest(unittest.TestCase):
    def test_every_rule_of_the_day_belongs_to_a_number_or_is_shown_as_it_is(self) -> None:
        """What is shown with the balance itself: tests/test_balance.py."""
        sections = ("night", "exertion", "illness", "injury", "cycle", "advice", "evening", "challenges")
        named = {v for s in sections for key, v in RULES[s].items() if key == "rule" or key.endswith("_rule")}
        new = RULES.rule_ids() - Rules.load("v2").rule_ids()
        self.assertEqual(new - named, {"impression_first", "shown_only"})
        self.assertTrue(named <= new)


if __name__ == "__main__":
    unittest.main()
