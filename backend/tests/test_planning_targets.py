"""Targets and the stretches of a session: fixed cases, then every session of the example and random seasons."""

from __future__ import annotations

import unittest
from datetime import date, timedelta

from app.services.planning import (
    Kind,
    Measure,
    Modality,
    Role,
    Rules,
    Session,
    Threshold,
    Thresholds,
    Zone,
    Zones,
    build_workout,
    target,
    text,
    thresholds_from_garmin,
)
from tests.planning_examples import EXAMPLES, walk
from tests.planning_random import random_examples

DAY = date(2027, 5, 4)
RECENT = DAY - timedelta(days=30)
KNOWN = Thresholds(
    heart_rate=Threshold(170),
    max_heart_rate=190,
    zone_floors=(100, 120, 140, 160, 175),
    run_speed=Threshold(3.5, RECENT),
    swim_speed=Threshold(1.0, RECENT),
    power=Threshold(250, RECENT),
)
ENDURANCE = [m for m in Modality if m not in (Modality.STRENGTH, Modality.OTHER)]


def hard(modality: Modality, kind: Kind, minutes: int, reps: int, rep: int, indoor: bool = False) -> Session:
    return Session(DAY, modality, kind, minutes, Zones(low=minutes), reps=reps, rep_minutes=rep, indoor=indoor)


class TargetTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rules = Rules.load()

    def aim(self, modality: Modality, zone: Zone, known: Thresholds = KNOWN, indoor: bool = False):
        return target(modality, zone, known, self.rules, DAY, indoor)

    def test_easy_running_goes_by_heart_rate_and_threshold_by_pace(self) -> None:
        easy, mid = self.aim(Modality.RUN, Zone.LOW), self.aim(Modality.RUN, Zone.MID)
        self.assertEqual((easy.main, easy.heart_rate.high), (Measure.HEART_RATE, 153))
        self.assertEqual(mid.main, Measure.PACE)
        self.assertAlmostEqual(mid.speed.high, 3.5)
        self.assertEqual((mid.heart_rate.low, mid.heart_rate.high), (153, 170))

    def test_watts_only_indoors(self) -> None:
        inside, outside = (self.aim(Modality.BIKE, Zone.MID, indoor=i) for i in (True, False))
        self.assertEqual((inside.main, inside.power.low, inside.power.high), (Measure.POWER, 212.5, 237.5))
        self.assertEqual((outside.main, outside.power), (Measure.HEART_RATE, None))

    def test_trail_and_skiing_have_no_pace(self) -> None:
        for modality in (Modality.TRAIL, Modality.XC_CLASSIC, Modality.XC_SKATE):
            for zone in Zone:
                aim = self.aim(modality, zone)
                self.assertIsNone(aim.speed)
                self.assertIn("target_terrain", aim.why)

    def test_swimming_has_pace_or_impression_but_no_heart_rate(self) -> None:
        self.assertEqual(self.aim(Modality.SWIM, Zone.LOW).main, Measure.PACE)
        bare = self.aim(Modality.SWIM, Zone.LOW, Thresholds(heart_rate=Threshold(170)))
        self.assertEqual((bare.main, bare.heart_rate), (Measure.EFFORT, None))

    def test_heart_rate_is_only_a_hint_in_intervals(self) -> None:
        aim = self.aim(Modality.XC_SKATE, Zone.HIGH)
        self.assertEqual((aim.main, aim.heart_rate_lags, aim.heart_rate.low), (Measure.EFFORT, True, 170))

    def test_nothing_known_leaves_the_impression(self) -> None:
        for modality in ENDURANCE:
            for zone in Zone:
                aim = self.aim(modality, zone, Thresholds(), indoor=True)
                self.assertEqual(aim.main, Measure.EFFORT)
                self.assertTrue(aim.effort.low < aim.effort.high)

    def test_garmin_zones_stand_in_for_the_threshold(self) -> None:
        known = Thresholds(zone_floors=(100, 120, 140, 160, 175))
        mid = self.aim(Modality.BIKE, Zone.MID, known)
        self.assertEqual((mid.heart_rate.low, mid.heart_rate.high), (140, 160))
        self.assertIn("heart_rate_from:garmin_zones", mid.notes)

    def test_own_entries_go_first(self) -> None:
        own = Thresholds(run_speed=Threshold(4.0, DAY), bounds={Modality.BIKE: (135, 155)})
        known = KNOWN.with_own(own)
        self.assertAlmostEqual(self.aim(Modality.RUN, Zone.MID, known).speed.high, 4.0)
        self.assertEqual(self.aim(Modality.BIKE, Zone.MID, known).heart_rate.high, 155)
        self.assertEqual(self.aim(Modality.RUN, Zone.MID, known).heart_rate.high, 170)
        self.assertEqual(known.power, KNOWN.power)

    def test_an_old_threshold_is_not_used(self) -> None:
        old = Thresholds(heart_rate=Threshold(170), run_speed=Threshold(3.5, date(2021, 12, 1)))
        aim = self.aim(Modality.RUN, Zone.MID, old)
        self.assertEqual((aim.main, aim.speed), (Measure.HEART_RATE, None))
        self.assertIn("threshold_stale:run_speed", aim.notes)

    def test_values_in_the_wrong_unit_are_refused(self) -> None:
        for wrong in ({"run_speed": Threshold(0.35)}, {"run_speed": Threshold(12.6)}, {"power": Threshold(4.1)}):
            with self.assertRaises(ValueError):
                Thresholds(**wrong)
        with self.assertRaises(ValueError):
            Thresholds(zone_floors=(100, 120, 110, 160, 175))
        with self.assertRaises(ValueError):
            Thresholds(bounds={Modality.RUN: (170, 150)})

    def test_from_garmin(self) -> None:
        raw = {f"zone{n}Floor": f for n, f in enumerate((100, 120, 140, 160, 175), 1)}
        known = thresholds_from_garmin(raw | {"lactateThresholdHeartRateUsed": 170, "maxHeartRateUsed": 190}, 250, DAY)
        self.assertEqual((known.heart_rate.value, known.zone_floors[2], known.power.value), (170, 140, 250))
        empty = thresholds_from_garmin({"lactateThresholdHeartRateUsed": 0, "zone1Floor": None}, None, None)
        self.assertEqual(empty, Thresholds())

    def test_every_target_rule_is_shown_somewhere(self) -> None:
        used = {r for m in ENDURANCE for z in Zone for i in (True, False) for r in self.aim(m, z, indoor=i).why}
        self.assertEqual(used, {r for r in self.rules.rule_ids() if r.startswith("target_")})


class WorkoutTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rules = Rules.load()

    def test_intervals(self) -> None:
        workout = build_workout(hard(Modality.RUN, Kind.INTERVALS, 55, 5, 4), KNOWN, self.rules)
        warmup, main, cooldown = workout.blocks
        self.assertEqual(main.repeat, 5)
        self.assertEqual([(s.role, s.seconds) for s in main.steps], [(Role.WORK, 240), (Role.RECOVERY, 120)])
        self.assertEqual((warmup.seconds, cooldown.seconds), (15 * 60, 10 * 60))

    def test_strength_has_no_steps(self) -> None:
        session = Session(DAY, Modality.STRENGTH, Kind.STRENGTH, 40, Zones())
        workout = build_workout(session, KNOWN, self.rules)
        self.assertEqual(workout.blocks, ())
        self.assertEqual(text.lines(workout), ["40 min, Inhalt frei"])

    def test_too_short_is_an_error(self) -> None:
        with self.assertRaises(ValueError):
            build_workout(hard(Modality.RUN, Kind.INTERVALS, 20, 5, 4), KNOWN, self.rules)

    def test_every_planned_session_adds_up(self) -> None:
        seasons = [walk(e, self.rules) for e in [*EXAMPLES.values(), *random_examples(self.rules, 150, 20261222)]]
        seen = 0
        for session in (s for plans in seasons for plan in plans for s in plan.sessions):
            workout = build_workout(session, KNOWN, self.rules)
            if session.kind is Kind.STRENGTH:
                continue
            seen += 1
            self.assertEqual(workout.seconds, session.minutes * 60, session)
            steps = [(b.repeat, s) for b in workout.blocks for s in b.steps]
            self.assertTrue(all(s.seconds >= 15 for _, s in steps), session)
            work = sum(n * s.seconds for n, s in steps if s.role is Role.WORK) / 60
            self.assertAlmostEqual(work, session.zones.mid + session.zones.high, msg=str(session))
            if session.hard:
                warmup, cooldown = workout.blocks[0].seconds, workout.blocks[-1].seconds
                self.assertGreaterEqual(warmup + cooldown, 9 * 60, session)
                self.assertGreaterEqual(warmup, cooldown, session)
        self.assertGreater(seen, 5000)


class TextTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rules = Rules.load()

    def lines(self, session: Session, known: Thresholds = KNOWN) -> list[str]:
        return text.lines(build_workout(session, known, self.rules))

    def test_threshold_run(self) -> None:
        self.assertEqual(
            self.lines(hard(Modality.RUN, Kind.THRESHOLD, 50, 2, 10)),
            [
                "16 min Einwärmen: Puls bis 153, 5:50–7:20 min/km, Anstrengung 2–4 von 10",
                "2 × 10 min Belastung: 4:45–5:10 min/km, Puls 153–170, Anstrengung 5–6 von 10",
                "2 × 2 min Pause: Puls bis 153, 5:50–7:20 min/km, Anstrengung 2–4 von 10",
                "10 min Auslaufen: Puls bis 153, 5:50–7:20 min/km, Anstrengung 2–4 von 10",
            ],
        )

    def test_indoor_ride(self) -> None:
        session = hard(Modality.BIKE, Kind.INTERVALS, 55, 5, 4, indoor=True)
        self.assertEqual(text.title(session), "Rad indoor: Intervalle 5 × 4 min")
        self.assertIn(
            "5 × 4 min Belastung: 260–300 W, Puls gegen Ende über 170, Anstrengung 7–9 von 10", self.lines(session)
        )

    def test_swim(self) -> None:
        self.assertIn(
            "3 × 8 min Belastung: 1:44–1:51 min/100 m, Anstrengung 5–6 von 10",
            self.lines(hard(Modality.SWIM, Kind.THRESHOLD, 45, 3, 8)),
        )

    def test_durations(self) -> None:
        self.assertEqual([text.duration(s) for s in (90, 600, 3600, 5400)], ["1:30 min", "10 min", "1:00 h", "1:30 h"])


if __name__ == "__main__":
    unittest.main()
