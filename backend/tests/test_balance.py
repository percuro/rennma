"""The balance of a day, morning and evening: the impression first, what it means for the plan, what is asked."""

import json
import unittest
from datetime import date, datetime, timedelta

from app.models.daily import DailyValues
from app.models.garmin import GarminLink
from app.models.plan import PlanSession
from app.services.plan_blocks import rules
from tests.test_health_entries import TODAY, HealthTestCase, ago


class BalanceTestCase(HealthTestCase):
    def read(self, client=None, lang: str = "de") -> dict:
        response = (client or self.alex).get(f"/v1/balance?lang={lang}")
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def answer(self, method: str, path: str, json=None, status: int = 200) -> dict:
        response = self.alex.request(method, f"/v1/balance{path}", json=json)
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def feel(self, feeling: int | None) -> dict:
        return self.answer("PUT", "/feeling", {"feeling": feeling})

    def day(self, back: int = 0, **values) -> None:
        with self.env.SessionLocal() as db:
            day = self.env.today - timedelta(days=back)
            row = db.query(DailyValues).filter_by(user_id=self.alex_id, day=day).one_or_none()
            if row is None:
                row = DailyValues(user_id=self.alex_id, day=day)
                db.add(row)
            for name, value in values.items():
                setattr(row, name, value)
            db.commit()

    def usual(self, days: int = 28, **more) -> None:
        """Four quiet weeks: seven and a half hours of sleep, a pulse of 48 or 50, an HRV of 60 or 62."""
        for back in range(1, days + 1):
            values = {"sleep_seconds": 27000, "resting_heart_rate": 48 + 2 * (back % 2), "hrv": 60 + 2 * (back % 2)}
            self.day(back, **values, **more)

    def session(self, kind: str = "threshold", modality: str = "run", day: date = TODAY, minutes: int = 80) -> int:
        """One session on that day, in a week that is there already."""
        with self.env.SessionLocal() as db:
            rows = db.query(PlanSession).filter(PlanSession.user_id == self.alex_id)
            for other in rows.filter(PlanSession.day == day):
                db.delete(other)
            week = rows.first().week
            hard = kind in ("threshold", "intervals")
            row = PlanSession(
                user_id=self.alex_id,
                week_id=week.id,
                uid=f"test-{day}-{kind}-{modality}",
                day=day,
                planned_day=day,
                modality=modality,
                group={"bike": "bike", "strength": "strength", "xc_skate": "other"}.get(modality, "run"),
                kind=kind,
                minutes=minutes,
                reps=3 if hard else 0,
                rep_minutes=10 if hard else 0,
                zone_low=minutes - 30 if hard else minutes,
                zone_mid=30 if hard else 0,
                zone_high=0,
                discipline=None,
                tags=[],
                why=[],
                indoor=False,
                name=None,
                state=None,
                changed_at=datetime(2026, 11, 24),
            )
            db.add(row)
            db.commit()
            return row.id

    def advice(self, found: dict, session_id: int, where: str = "sessions") -> dict:
        return next(a for a in found["morning"][where] if a["session"]["id"] == session_id)


class MorningTests(BalanceTestCase):
    def test_nothing_known(self):
        found = self.read()
        self.assertEqual((found["part"], found["ask"], found["evening"]), ("morning", None, None))
        morning = found["morning"]
        self.assertEqual((morning["asks_feeling"], morning["waiting"], morning["night"]), (True, False, None))
        self.assertEqual((morning["has_plan"], morning["sessions"]), (False, []))
        self.assertEqual(morning["advice"]["level"], "easy")
        self.assertIn("little_history", morning["advice"]["notes"])

    def test_the_impression_comes_before_the_night(self):
        self.usual()
        self.day(sleep_seconds=20000, sleep_score=55, hrv=60, resting_heart_rate=57, battery_high=61)
        found = self.read()["morning"]
        self.assertEqual((found["asks_feeling"], found["waiting"], found["night"]), (True, False, None))
        night = self.feel(3)["morning"]["night"]
        self.assertEqual((night["sleep_seconds"], night["usual_sleep"], night["sleep_short"]), (20000, 27000, True))
        self.assertEqual((night["resting_heart_rate"], night["heart_rate_high"], night["battery"]), (57, True, 61))
        self.assertIsNone(night["cycle"])

    def test_waiting_only_for_a_night_that_can_come(self):
        def waiting() -> bool:
            return self.read()["morning"]["waiting"]

        self.day(1, sleep_seconds=27000)
        self.assertFalse(waiting(), "nothing connected")
        with self.env.SessionLocal() as db:
            link = GarminLink(user_id=self.alex_id, secret="x", hint="x", expires_on=self.env.today)
            db.add(link)
            db.commit()
        self.assertTrue(waiting())
        self.env.hour = 20
        self.assertFalse(waiting(), "nobody waits for it in the evening")
        self.env.hour = 7
        self.day(1, sleep_seconds=None)
        self.assertFalse(waiting(), "the watch is not worn in bed")
        self.day(1, sleep_seconds=27000)
        self.day(sleep_seconds=27000)
        self.assertFalse(waiting(), "it is there")

    def test_skipped_is_an_answer(self):
        self.day(sleep_seconds=27000)
        found = self.feel(None)["morning"]
        self.assertEqual((found["asks_feeling"], found["feeling"]), (False, None))
        self.assertIsNotNone(found["night"])
        # Said later after all
        self.assertEqual(self.feel(4)["morning"]["feeling"], 4)

    def test_a_short_night_counts_only_together_with_a_raised_pulse(self):
        self.usual()
        for sleep, pulse, level in ((19000, 49, "good"), (27000, 58, "good"), (19000, 58, "easy")):
            self.day(sleep_seconds=sleep, resting_heart_rate=pulse, hrv=61)
            self.assertEqual(self.feel(3)["morning"]["readiness"]["level"], level, (sleep, pulse))
        # Whoever feels good trains as planned, and it stands there as a hint
        self.assertEqual(self.feel(5)["morning"]["readiness"]["level"], "good")
        self.assertEqual(self.feel(2)["morning"]["readiness"]["level"], "easy")

    def test_the_battery_and_the_stress_decide_nothing(self):
        self.usual()
        self.day(sleep_seconds=27000, resting_heart_rate=49, hrv=61)
        before = self.feel(3)["morning"]
        self.day(battery_high=5, battery_low=1, stress=95)
        after = self.read()["morning"]
        self.assertEqual((after["readiness"], after["advice"]), (before["readiness"], before["advice"]))

    def test_what_it_rests_on_is_told(self):
        keys = [rule["rule"] for rule in self.read()["morning"]["why"]]
        self.assertEqual(keys, ["today_readiness", "impression_first", "night_short", "shown_only"])
        self.entries("PUT", "/cycle", {"on": True})
        keys = [rule["rule"] for rule in self.read()["morning"]["why"]]
        self.assertEqual(keys[-2:], ["cycle_compare", "cycle_form"])
        german, english = (self.read(lang=lang)["morning"]["why"][0]["text"] for lang in ("de", "en"))
        self.assertNotEqual(german, english)

    def test_everyone_has_their_own(self):
        self.feel(1)
        self.ill("severe")
        found = self.read(self.sam)
        self.assertEqual((found["health"]["ill"], found["morning"]["feeling"]), (None, None))

    def test_a_lowered_hrv_in_the_second_half_is_only_a_hint(self):
        self.usual()
        for back in range(7):
            self.day(back, hrv=50, sleep_seconds=27000)
        self.assertEqual(self.feel(3)["morning"]["readiness"]["level"], "easy")
        self.entries("PUT", "/cycle", {"on": True})
        self.entries("POST", json={"kind": "period", "start": ago(20)}, status=201)
        found = self.read()["morning"]
        self.assertEqual((found["readiness"]["level"], found["night"]["cycle"]), ("good", "doubtful"))
        # In the first half it counts as always
        self.entries("POST", json={"kind": "period", "start": ago(4)}, status=201)
        found = self.read()["morning"]
        self.assertEqual((found["readiness"]["level"], found["night"]["cycle"]), ("easy", None))


class SessionTests(BalanceTestCase):
    def setUp(self):
        super().setUp()
        self.ready()

    def tap(self, session_id: int, action: str, status: int = 200) -> dict:
        return self.answer("POST", f"/sessions/{session_id}", {"action": action}, status)

    def stored(self, session_id: int) -> dict:
        week = self.call("GET")["week"]["sessions"]
        return next(s for s in week if s["id"] == session_id)

    def test_on_a_good_day_there_is_nothing_to_tap(self):
        hard = self.session()
        advice = self.advice(self.feel(4), hard)
        self.assertEqual((advice["action"], advice["options"]), ("keep", []))
        self.assertEqual(self.tap(hard, "easier", 409)["detail"]["code"], "not_offered")

    def test_easier_and_back(self):
        hard = self.session()
        before = self.stored(hard)
        advice = self.advice(self.feel(2), hard)
        self.assertEqual(advice["action"], "easier")
        self.assertEqual((advice["options"][0], advice["options"][-1]), ("easier", "keep"))
        found = self.advice(self.tap(hard, "easier"), hard)["session"]
        self.assertEqual((found["kind"], found["minutes"], found["reps"]), ("easy", advice["minutes"], 0))
        self.assertEqual(
            found["adaptation"],
            {
                "action": "easier",
                "modality": "run",
                "kind": "threshold",
                "minutes": 80,
                "day": "2026-11-24",
                "can_undo": True,
            },
        )
        # The targets follow
        self.assertEqual(self.call("GET", f"/sessions/{hard}")["kind"], "easy")
        self.assertEqual(self.advice(self.answer("DELETE", f"/sessions/{hard}"), hard)["action"], "easier")
        self.assertEqual(self.stored(hard), before)
        self.assertEqual(self.answer("DELETE", f"/sessions/{hard}", status=409)["detail"]["code"], "nothing_to_undo")

    def test_moving_changes_places_with_an_easy_day(self):
        with self.env.SessionLocal() as db:
            db.query(PlanSession).filter(PlanSession.user_id == self.alex_id, PlanSession.day != TODAY).delete()
            db.commit()
        # A row must be left to find the week by
        hard = self.session()
        easy = self.session("easy", day=TODAY + timedelta(days=2), minutes=45)
        advice = self.advice(self.feel(2), hard)
        self.assertEqual((advice["options"], advice["move_to"]), (["easier", "move", "keep"], "2026-11-26"))
        found = self.tap(hard, "move")
        self.assertEqual([a["session"]["id"] for a in found["morning"]["sessions"]], [easy])
        self.assertEqual((self.stored(hard)["day"], self.stored(easy)["day"]), ("2026-11-26", "2026-11-24"))
        self.answer("DELETE", f"/sessions/{easy}")
        self.assertEqual((self.stored(hard)["day"], self.stored(easy)["day"]), ("2026-11-24", "2026-11-26"))
        self.assertIsNone(self.stored(hard)["adaptation"])

    def test_no_easy_day_no_button(self):
        with self.env.SessionLocal() as db:
            db.query(PlanSession).filter(PlanSession.user_id == self.alex_id, PlanSession.day != TODAY).delete()
            db.commit()
        hard = self.session()
        # Would lie right before the next hard one
        self.session("easy", day=TODAY + timedelta(days=1), minutes=45)
        self.session("intervals", day=TODAY + timedelta(days=2), minutes=60)
        advice = self.advice(self.feel(2), hard)
        self.assertEqual((advice["options"], advice["move_to"]), (["easier", "keep"], None))
        self.assertEqual(self.tap(hard, "move", 409)["detail"]["code"], "not_offered")

    def test_keeping_it_asks_no_more(self):
        hard = self.session()
        self.feel(2)
        advice = self.advice(self.tap(hard, "keep"), hard)
        self.assertEqual((advice["options"], advice["session"]["adaptation"]["action"]), ([], "kept"))
        self.assertEqual(self.stored(hard)["kind"], "threshold")

    def test_feeling_really_bad(self):
        hard = self.session()
        advice = self.advice(self.feel(1), hard)
        self.assertEqual((advice["action"], advice["options"]), ("rest", ["easier", "skip", "keep"]))
        found = self.advice(self.tap(hard, "skip"), hard)["session"]
        self.assertEqual((found["state"], found["adaptation"]["action"]), ("skipped", "skipped"))
        self.answer("DELETE", f"/sessions/{hard}")
        self.assertEqual(self.advice(self.tap(hard, "easier"), hard)["session"]["kind"], "easy")

    def test_what_is_done_stays(self):
        hard = self.session()
        self.feel(2)
        self.tap(hard, "easier")
        self.train("2026-11-24T10:00")
        self.assertEqual(self.answer("DELETE", f"/sessions/{hard}", status=409)["detail"]["code"], "session_done")
        self.assertFalse(self.advice(self.read(), hard)["session"]["adaptation"]["can_undo"])

    def test_nobody_taps_for_somebody_else(self):
        hard = self.session()
        self.feel(2)
        for method in ("POST", "DELETE"):
            response = self.sam.request(method, f"/v1/balance/sessions/{hard}", json={"action": "easier"})
            self.assertEqual(response.status_code, 404)

    def test_ill(self):
        hard = self.session()
        self.feel(5)
        entry = self.ill("severe")
        found = self.read()
        self.assertEqual((found["morning"]["readiness"]["level"], found["health"]["ill"]), ("rest", "severe"))
        self.assertEqual(self.advice(found, hard)["options"], ["skip", "keep"])
        self.assertFalse(found["morning"]["asks_feeling"])
        self.entries("PUT", f"/{entry}", {"kind": "illness", "start": ago(0), "severity": "mild"})
        advice = self.advice(self.read(), hard)
        self.assertEqual((advice["options"], advice["minutes"]), (["easier", "keep"], 30))

    def test_a_race_is_never_touched(self):
        race = self.session("race", minutes=100)
        for severity, note in (("severe", "race_ill_severe"), ("mild", "race_ill")):
            entry = self.ill(severity)
            advice = self.advice(self.read(), race)
            self.assertEqual((advice["options"], advice["action"]), ([], "keep"))
            self.assertIn(note, advice["notes"])
            for action in ("skip", "easier", "keep"):
                self.tap(race, action, 409)
            self.entries("DELETE", f"/{entry}")

    def test_an_injury_does_not_lower_the_form(self):
        self.usual()
        self.day(sleep_seconds=27000, resting_heart_rate=49, hrv=61)
        hard = self.session()
        before = self.feel(3)["morning"]["readiness"]
        self.hurt(run="no")
        found = self.read()
        self.assertEqual(found["morning"]["readiness"], before)
        advice = self.advice(found, hard)
        self.assertEqual((advice["options"], advice["modality"]), (["replace", "skip", "keep"], "bike"))
        replaced = self.advice(self.tap(hard, "replace"), hard)["session"]
        self.assertEqual((replaced["modality"], replaced["group"], replaced["kind"]), ("bike", "bike", "easy"))
        self.assertEqual(replaced["minutes"], 80)

    def test_the_rest_of_the_week_after_an_injury(self):
        hard = self.session()
        with self.env.SessionLocal() as db:
            later = db.query(PlanSession).filter(PlanSession.day > TODAY, PlanSession.modality == "run").first()
            later_id = later.id
        self.assertEqual(self.read()["morning"]["later"], [])
        self.hurt(run="no")
        advice = self.advice(self.read(), later_id, "later")
        self.assertIn("skip", advice["options"])
        self.tap(later_id, "skip")
        advice = self.advice(self.read(), later_id, "later")
        self.assertEqual((advice["session"]["state"], advice["options"]), ("skipped", []))
        self.answer("DELETE", f"/sessions/{later_id}")
        self.assertIn("skip", self.advice(self.read(), later_id, "later")["options"])
        self.assertIn("skip", self.advice(self.read(), hard)["options"])

    def test_only_easily(self):
        hard = self.session()
        self.hurt(run="easy")
        advice = self.advice(self.read(), hard)
        self.assertEqual((advice["options"], advice["notes"]), (["easier", "keep"], ["sport_easy"]))


class AdviceTests(BalanceTestCase):
    """Without a plan: how intense today may be."""

    def month(self, last_hard: int = 4) -> None:
        for back in range(1, 27, 2):
            day = TODAY - timedelta(days=back)
            hard = back == last_hard or back == last_hard + 1
            zones = {"zone1": 600, "zone2": 600, "zone4": 1500} if hard else {"zone1": 1500, "zone2": 1200}
            self.train(f"{day}T17:00", minutes=50, **zones)

    def test_the_levels(self):
        self.usual()
        self.day(sleep_seconds=27000, resting_heart_rate=49, hrv=61)
        self.month(last_hard=6)
        self.assertEqual(self.feel(4)["morning"]["advice"]["level"], "hard")
        self.assertEqual(self.feel(2)["morning"]["advice"]["level"], "easy")
        self.assertEqual(self.feel(1)["morning"]["advice"]["level"], "rest")
        advice = self.feel(4)["morning"]["advice"]
        self.assertEqual((advice["modality"], advice["group"]), ("run", "run"))
        self.assertLessEqual(advice["minutes_from"], advice["minutes_to"])
        self.assertTrue(advice["why"])

    def test_without_heart_rate_zones_only_the_feel(self):
        self.month()
        advice = self.feel(4)["morning"]["advice"]
        self.assertEqual((advice["heart_rate_from"], advice["heart_rate_to"]), (None, None))
        self.assertIsNotNone(advice["effort_to"])

    def test_an_injury_names_what_goes(self):
        self.month()
        self.hurt(run="no")
        advice = self.feel(4)["morning"]["advice"]
        self.assertNotIn("run", advice["sports"])
        self.assertNotEqual(advice["modality"], "run")

    def test_today_s_training_changes_nothing_about_it(self):
        self.month()
        before = self.feel(3)["morning"]["advice"]
        self.train("2026-11-24T10:00", minutes=90, zone4=3000)
        self.assertEqual(self.read()["morning"]["advice"], before)

    def test_said_to_be_hard_counts_as_hard(self):
        self.usual()
        self.day(sleep_seconds=27000, resting_heart_rate=49, hrv=61)
        self.month(last_hard=6)
        yesterday = self.train("2026-11-23T18:00", "strength", 40, "strength_training")
        self.assertEqual(self.feel(4)["morning"]["advice"]["level"], "hard")
        response = self.alex.put(f"/v1/activities/{yesterday}/exertion", json={"exertion": 8})
        self.assertEqual((response.status_code, response.json()["exertion"]), (200, 8))
        self.assertNotEqual(self.read()["morning"]["advice"]["level"], "hard")
        for client, value, status in ((self.sam, 3, 404), (self.alex, 11, 422), (self.alex, None, 200)):
            response = client.put(f"/v1/activities/{yesterday}/exertion", json={"exertion": value})
            self.assertEqual(response.status_code, status)


class EveningTests(BalanceTestCase):
    def setUp(self):
        super().setUp()
        self.env.hour = 20

    def nights(self) -> None:
        for back in range(28):
            day = TODAY - timedelta(days=back)
            self.day(
                back,
                sleep_seconds=27000,
                sleep_start=datetime(day.year, day.month, day.day) - timedelta(hours=1),
                sleep_end=datetime(day.year, day.month, day.day, 6, 30),
            )

    def test_against_the_own_mean(self):
        for back in range(1, 11):
            self.day(back, steps=8000 + 100 * back, floors=10, stress=30)
        self.day(steps=9100, floors=0, stress=44, battery_last=22, battery_charged=60, battery_drained=71)
        found = self.read()
        self.assertEqual(found["part"], "evening")
        evening = found["evening"]
        self.assertEqual(evening["steps"], {"value": 9100, "usual": 8550})
        self.assertEqual(evening["floors"], {"value": 0, "usual": 10})
        self.assertEqual(evening["stress"], {"value": 44, "usual": 30})
        self.assertEqual((evening["battery_last"], evening["battery_drained"]), (22, 71))

    def test_what_is_not_known_is_said(self):
        evening = self.read()["evening"]
        self.assertEqual(evening["steps"], {"value": None, "usual": None})
        self.assertEqual((evening["bedtime"], evening["tomorrow_planned"], evening["tomorrow"]), (None, False, []))
        self.assertEqual((evening["minutes_done"], evening["minutes_planned"]), (0, None))

    def test_training_against_the_plan_and_tomorrow(self):
        self.ready()
        self.session(minutes=80)
        tomorrow = self.session("easy", day=TODAY + timedelta(days=1), minutes=45)
        self.train("2026-11-24T17:00", minutes=62)
        evening = self.read()["evening"]
        self.assertEqual((evening["minutes_done"], evening["minutes_planned"]), (62, 80))
        self.assertEqual([s["id"] for s in evening["tomorrow"]], [tomorrow])
        self.assertTrue(evening["tomorrow_planned"])

    def test_when_to_go_to_bed(self):
        self.nights()
        bedtime = self.read()["evening"]["bedtime"]
        self.assertEqual(bedtime["wake"], "06:30")
        self.assertRegex(bedtime["at"], r"^2[23]:\d\d$")

    def test_late_training_is_a_hint(self):
        self.nights()
        self.train("2026-11-24T10:00")
        self.assertFalse(self.read()["evening"]["late"])
        self.train("2026-11-24T19:00", minutes=60)
        evening = self.read()["evening"]
        self.assertTrue(evening["late"])
        self.assertIn("late_training", [rule["rule"] for rule in evening["why"]])

    def test_one_question_after_training(self):
        run = self.train("2026-11-24T17:00")
        ask = self.read()["ask"]
        self.assertEqual((ask["kind"], ask["activity"]["id"]), ("exertion", run))
        self.alex.put(f"/v1/activities/{run}/exertion", json={"exertion": 0})
        self.assertIsNone(self.read()["ask"])


class AskTests(BalanceTestCase):
    def test_still_ill_until_well_again(self):
        entry = self.ill("mild")
        self.assertIsNone(self.read()["ask"])
        self.to("2026-11-25")
        self.assertEqual(self.read()["ask"]["kind"], "still_ill")
        self.assertIsNone(self.answer("PUT", f"/entries/{entry}/unchanged")["ask"])
        self.to("2026-11-26")
        self.assertEqual(self.read()["ask"]["entry_id"], entry)
        well = {"kind": "illness", "start": "2026-11-24", "severity": "mild", "well_on": "2026-11-26"}
        self.entries("PUT", f"/{entry}", well)
        found = self.read()
        self.assertIsNone(found["ask"])
        self.assertEqual((found["health"]["ill"], found["health"]["easy_until"]), (None, "2026-11-27"))
        self.assertEqual(found["morning"]["readiness"]["level"], "easy")
        self.to("2026-11-28")
        self.assertIsNone(self.read()["health"]["easy_until"])

    def test_after_a_long_illness_the_plan_can_be_made_anew(self):
        self.ready()
        entry = self.ill("severe", ago(8))
        self.assertTrue(self.read()["health"]["see_doctor"])
        self.entries("PUT", f"/{entry}", {"kind": "illness", "start": ago(8), "severity": "severe", "well_on": ago(0)})
        self.assertEqual(self.read()["ask"]["kind"], "replan")
        found = self.answer("PUT", f"/entries/{entry}/replan", {"replan": True})
        self.assertIsNone(found["ask"])
        self.assertTrue(found["morning"]["has_plan"])

    def test_sick_days_do_not_change_what_is_usual(self):
        self.usual()
        for back in range(1, 11):
            self.day(back, resting_heart_rate=66, sleep_seconds=15000, hrv=30)
        self.day(sleep_seconds=27000, resting_heart_rate=49, hrv=61)
        self.assertLess(self.feel(3)["morning"]["night"]["usual_sleep"], 27000)
        self.ill("severe", ago(10), well_on=ago(0))
        night = self.read()["morning"]["night"]
        self.assertEqual((night["usual_sleep"], night["usual_heart_rate"]), (27000, 49))

    def test_pain_in_a_sport_that_goes_only_easily(self):
        entry = self.hurt(run="easy", bike="no")
        self.train("2026-11-24T10:00", minutes=20)
        ask = self.read()["ask"]
        self.assertEqual((ask["kind"], ask["entry_id"], ask["modality"]), ("pain", entry, "run"))
        ask = self.answer("PUT", f"/entries/{entry}/pain", {"modality": "run", "pain": "clear"})["ask"]
        self.assertEqual((ask["kind"], ask["modality"]), ("block_sport", "run"))
        found = self.answer("PUT", f"/entries/{entry}/block", {"modality": "run", "block": True})
        self.assertEqual({s["modality"]: s["level"] for s in found["health"]["sports"]}, {"run": "no", "bike": "no"})
        self.assertEqual(found["ask"]["kind"], "exertion")

    def test_an_injury_is_asked_about_once_a_week(self):
        entry = self.hurt(run="no", body_part="knee")
        self.to("2026-11-30")
        self.assertIsNone(self.read()["ask"])
        self.to("2026-12-01")
        self.assertEqual(self.read()["ask"], {**self.read()["ask"], "kind": "injury_changed", "entry_id": entry})
        self.assertIsNone(self.answer("PUT", f"/entries/{entry}/unchanged")["ask"])
        self.assertFalse(self.read()["health"]["see_doctor"])
        self.to("2026-12-08")
        found = self.read()["health"]
        self.assertEqual((found["see_doctor"], found["body_parts"]), (True, ["knee"]))

    def test_the_overview_never_says_why(self):
        self.ready()
        self.session()
        self.ill("severe")
        self.hurt(run="no", body_part="knee")
        overview = self.alex.get("/v1/overview/today?date=2026-11-24").json()
        self.assertEqual(overview["readiness"], {"level": "rest"})
        text = json.dumps(overview)
        for word in ("ill", "knee", "injur", "blocked"):
            self.assertNotIn(word, text.replace("skill", ""))

    def test_every_rule_that_is_named_can_be_explained(self):
        book = rules()
        for section in ("night", "exertion", "illness", "injury", "cycle", "advice", "evening", "challenges"):
            for name, value in book[section].items():
                if name == "rule" or name.endswith("_rule"):
                    self.assertIn(value, book["rules"])


class InShortTests(BalanceTestCase):
    """What vorzimma shows of it: GET /v1/overview/today."""

    def short(self, query: str = "", **headers) -> dict | None:
        response = self.alex.get(f"/v1/overview/today{query}", headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["balance"]

    def test_first_the_impression(self):
        nothing = {"advice": None, "session": None, "challenge": None}
        self.assertEqual(self.short(), {"asks_feeling": True, **nothing})
        self.assertIsNone(self.short("?date=2026-11-25"))
        found = self.feel(4)["morning"]["advice"]
        self.assertEqual(
            self.short(),
            {
                "asks_feeling": False,
                "advice": {
                    "level": found["level"],
                    "sport": found["group"],
                    "minutes_from": found["minutes_from"],
                    "minutes_to": found["minutes_to"],
                },
                "session": None,
                "challenge": None,
            },
        )

    def test_in_the_evening_nobody_is_asked_any_more(self):
        self.env.hour = 18
        self.assertFalse(self.short()["asks_feeling"])
        self.assertIsNotNone(self.short()["advice"])

    def test_with_a_plan_what_is_still_to_be_decided(self):
        self.ready()
        hard = self.session()
        self.feel(4)
        self.assertEqual((self.short()["advice"], self.short()["session"]), (None, None))
        self.feel(2)
        self.assertEqual(self.short()["session"], "easier")
        self.answer("POST", f"/sessions/{hard}", {"action": "easier"})
        self.assertIsNone(self.short()["session"])
        self.answer("DELETE", f"/sessions/{hard}")
        self.ill("severe")
        self.assertEqual(self.short()["session"], "rest")
        self.answer("POST", f"/sessions/{hard}", {"action": "keep"})
        self.assertIsNone(self.short()["session"])

    def test_the_challenge_in_the_language_of_the_other_app(self):
        offer = self.read()["challenge"]["offers"][0]
        self.assertIsNone(self.short()["challenge"])
        self.answer("PUT", "/challenge", {"key": offer["key"]})
        german = self.short(**{"Accept-Language": "de"})["challenge"]
        self.assertEqual(german["text"], offer["text"])
        self.assertNotEqual(self.short(**{"Accept-Language": "en-GB"})["challenge"]["text"], offer["text"])
        # Chosen before the impression was given: it stands there anyway
        self.assertTrue(self.short()["asks_feeling"])

    def test_never_why_and_nothing_measured(self):
        self.ready()
        self.session()
        self.usual()
        self.day(sleep_seconds=19000, resting_heart_rate=58, hrv=41, battery_high=37)
        self.ill("severe")
        self.hurt(run="no", body_part="knee")
        overview = self.alex.get("/v1/overview/today").json()
        self.assertEqual((overview["readiness"], overview["balance"]["session"]), ({"level": "rest"}, "rest"))
        text = json.dumps(overview)
        for word in ("ill", "knee", "injur", "blocked", "19000", "58", "41", "37"):
            self.assertNotIn(word, text)


if __name__ == "__main__":
    unittest.main()
