"""How the person is: the values of the days from Garmin, the form of the day, the suggestion."""

import logging
import unittest
from datetime import UTC, date, datetime, timedelta

import httpx

from app.models.daily import DailyValues
from app.models.garmin import GarminLink
from app.services import garmin_days
from app.services.garmin_client import UnexpectedAnswer
from tests.support import PASSWORD, UsersSetupMixin
from tests.test_garmin_sync import SyncTestCase

TODAY = date(2026, 11, 24)
SUMMARIES = "/usersummary-service/v2/dailysummaries"
SLEEP = "/sleep-service/sleep/dailySleepSummariesByDate"
HRV = "/hrv-service/hrv/daily"
ZONES = "/biometric-service/heartRateZones/v2"


def night(day: str, seconds: int = 26400, score: int | None = 78) -> dict:
    return {"calendarDate": day, "sleepTimeSeconds": seconds, "sleepScores": {"overall": {"value": score}}}


def clock(at: str) -> int:
    """A time on the wall as Garmin sends it."""
    return int(datetime.fromisoformat(at).replace(tzinfo=UTC).timestamp() * 1000)


def hrv(day: str, value: int = 58, status: str = "BALANCED", phrase: str = "HRV_BALANCED_1") -> dict:
    return {"calendarDate": day, "lastNightAvg": value, "status": status, "feedbackPhrase": phrase}


def summary(day: str) -> dict:
    return {
        "calendarDate": day,
        "heartRate": {"minValue": 44, "maxValue": 160, "restingValue": 49},
        "bodyBattery": {"minValue": 21, "maxValue": 88, "latestValue": 64, "chargedValue": 61, "drainedValue": 40},
        "movement": {"steps": {"value": 8412}, "floorsAscended": {"value": 6.0}},
        "stress": {"avgLevel": 31},
    }


class ReadTests(unittest.TestCase):
    def test_what_is_not_there_is_no_value(self):
        day = date(2026, 11, 24)
        found = garmin_days.summaries({"data": [{"calendarDate": "2026-11-24", "bodyBattery": {"minValue": 0}}]})
        self.assertEqual(set(found[day].values()), {None})
        self.assertEqual(garmin_days.sleep([night("2026-11-24", 0), {"calendarDate": None}]), {})
        self.assertIsNone(
            garmin_days.sleep([{"calendarDate": "2026-11-24", "sleepTimeSeconds": 9}])[day]["sleep_score"]
        )

    def test_no_floors_are_a_value_only_where_the_watch_was_worn(self):
        def floors(**movement) -> int | None:
            entry = {"calendarDate": "2026-11-24", "movement": movement}
            return garmin_days.summaries({"data": [entry]})[TODAY]["floors"]

        self.assertEqual(floors(steps={"value": 900}, floorsAscended={"value": 0.0}), 0)
        self.assertEqual(floors(steps={"value": 900}, floorsAscended={"value": 12.6}), 13)
        self.assertIsNone(floors(steps={"value": 0}, floorsAscended={"value": 0.0}))
        self.assertIsNone(floors(steps={"value": 900}))
        self.assertIsNone(floors(steps={"value": 900}, floorsAscended={"value": None}))

    def test_when_the_night_began_and_ended(self):
        def hours(start: object, end: object) -> tuple:
            entry = {**night("2026-11-24"), "sleepStartTimestampLocal": start, "sleepEndTimestampLocal": end}
            found = garmin_days.sleep([entry])[TODAY]
            return found["sleep_start"], found["sleep_end"]

        start, end = clock("2026-11-23T22:41"), clock("2026-11-24T06:20")
        self.assertEqual(hours(start, end), (datetime(2026, 11, 23, 22, 41), datetime(2026, 11, 24, 6, 20)))
        for odd in ((None, end), (start, None), (end, start), (10**18, 10**18 + 1), (1, 2), (start - 10**8, end)):
            self.assertEqual(hours(*odd), (None, None), odd)

    def test_the_longer_of_two_is_the_night(self):
        found = garmin_days.sleep([night("2026-11-24", 26000), night("2026-11-24", 3000)])
        self.assertEqual(found[date(2026, 11, 24)]["sleep_seconds"], 26000)

    def test_garmin_is_learning(self):
        found = garmin_days.hrv({"hrvSummaries": [hrv("2026-11-23", 51, "NONE", "ONBOARDING_2"), hrv("2026-11-24")]})
        self.assertEqual([values["hrv_learning"] for values in found.values()], [True, False])
        self.assertEqual(garmin_days.hrv({"userProfilePk": 1}), {})

    def test_the_zones_for_all_sports(self):
        zones = garmin_days.heart_zones(
            [{"sport": "CYCLING", "zone1Floor": 90}, {"sport": "DEFAULT", "zone1Floor": 95}]
        )
        self.assertEqual(zones, {"zone1Floor": 95})
        self.assertIsNone(garmin_days.heart_zones([]))

    def test_answers_nobody_can_read(self):
        for read, answer in (
            (garmin_days.summaries, []),
            (garmin_days.sleep, {}),
            (garmin_days.hrv, []),
            (garmin_days.heart_zones, {}),
        ):
            self.assertRaises(UnexpectedAnswer, read, answer)


class DaysSyncTests(SyncTestCase):
    def setUp(self):
        super().setUp()
        logging.getLogger("app.services.garmin_sync").setLevel(logging.ERROR)
        self.addCleanup(logging.getLogger("app.services.garmin_sync").setLevel, logging.NOTSET)

    def rows(self) -> dict[str, DailyValues]:
        with self.env.SessionLocal() as db:
            return {row.day.isoformat(): row for row in db.query(DailyValues).order_by(DailyValues.day)}

    def test_four_weeks_at_first_then_the_last_one(self):
        self.garmin.days[SUMMARIES] = {"data": [summary("2026-11-24")]}
        self.garmin.days[SLEEP] = [night("2026-11-23"), night("2026-11-24")]
        self.garmin.days[HRV] = {"hrvSummaries": [hrv("2026-11-23")]}
        self.connect()
        self.sync.run_due()
        rows = self.rows()
        self.assertEqual(list(rows), ["2026-11-23", "2026-11-24"])
        today = rows["2026-11-24"]
        self.assertEqual((today.sleep_seconds, today.sleep_score, today.resting_heart_rate), (26400, 78, 49))
        self.assertEqual((today.battery_low, today.battery_high, today.battery_last, today.hrv), (21, 88, 64, None))
        self.assertEqual((today.battery_charged, today.battery_drained, today.stress), (61, 40, 31))
        self.assertEqual((today.steps, today.floors), (8412, 6))
        self.assertEqual(rows["2026-11-23"].hrv, 58)
        nights = sorted({(first, last) for path, first, last in self.garmin.asked_days if path == HRV})
        self.assertEqual((nights[0][0], nights[-1][1]), ("2026-10-27", "2026-11-24"))
        self.assertTrue(all((date.fromisoformat(b) - date.fromisoformat(a)).days <= 7 for a, b in nights))
        self.garmin.asked_days.clear()
        self.later(hours=2, minutes=1)
        self.sync.run_due()
        # One request each, and the zones only once a day
        self.assertEqual([path for path, _, _ in self.garmin.asked_days], [SUMMARIES, SLEEP, HRV])
        self.assertEqual(self.garmin.asked_days[1][1:], ("2026-11-17", "2026-11-24"))
        self.assertEqual(len(self.rows()), 2)

    def test_in_the_morning_the_night_is_waited_for(self):
        self.garmin.days[SLEEP] = [night("2026-11-23")]
        self.now = datetime(2026, 11, 24, 4, 50)
        self.connect()
        self.assertEqual(self.sync.run_due(), 1)
        # Not before five, then every quarter of an hour
        self.later(minutes=9)
        self.assertEqual(self.sync.run_due(), 0)
        self.later(minutes=6)
        self.assertEqual(self.sync.run_due(), 1)
        self.later(minutes=14)
        self.assertEqual(self.sync.run_due(), 0)
        self.garmin.days[SLEEP] = [night("2026-11-23"), night("2026-11-24")]
        self.later(minutes=1)
        self.assertEqual(self.sync.run_due(), 1)
        self.assertEqual(self.rows()["2026-11-24"].sleep_seconds, 26400)
        # It is there: back to every two hours
        self.later(minutes=30)
        self.assertEqual(self.sync.run_due(), 0)
        self.later(minutes=90)
        self.assertEqual(self.sync.run_due(), 1)

    def test_the_waiting_ends_at_nine(self):
        self.garmin.days[SLEEP] = [night("2026-11-23")]
        self.now = datetime(2026, 11, 24, 8, 40)
        self.connect()
        self.sync.run_due()
        self.later(minutes=15)
        self.assertEqual(self.sync.run_due(), 1)
        self.later(minutes=15)
        self.assertEqual(self.sync.run_due(), 0)

    def test_the_waiting_ends_when_the_person_says(self):
        """The latest time of the morning balance, which everybody can choose (day_settings.py)."""
        body = {"morning_latest": "10:00", "evening_at": "20:30"}
        self.assertEqual(self.alex.put("/v1/push/times", json=body).status_code, 200)
        self.garmin.days[SLEEP] = [night("2026-11-23")]
        self.now = datetime(2026, 11, 24, 9, 10)
        self.connect()
        self.sync.run_due()
        self.later(minutes=15)
        self.assertEqual(self.sync.run_due(), 1)
        self.later(minutes=40)
        self.assertEqual(self.sync.run_due(), 0)

    def test_nobody_waits_for_a_night_that_never_comes(self):
        self.garmin.days[SLEEP] = [night("2026-11-16")]
        self.now = datetime(2026, 11, 24, 6)
        self.connect()
        self.sync.run_due()
        self.later(minutes=30)
        self.assertEqual(self.sync.run_due(), 0)

    def test_a_strange_answer_costs_only_its_own_values(self):
        for strange in (httpx.Response(403), httpx.Response(404), httpx.Response(500), {"message": "?"}):
            with self.subTest(strange=strange):
                self.garmin.days[SLEEP] = strange
                self.garmin.days[HRV] = {"hrvSummaries": [hrv("2026-11-23")]}
                self.connect()
                self.later(hours=3)
                self.sync.run_due()
                state = self.state()
                self.assertEqual((state["state"], state["error"]), ("ok", None))
                self.assertEqual(self.rows()["2026-11-23"].hrv, 58)
                with self.env.SessionLocal() as db:
                    # Not complete: the next time four weeks again
                    self.assertIsNone(db.query(GarminLink).one().days_until)

    def test_the_impression_survives_a_sync(self):
        self.assertEqual(self.alex.put("/v1/recovery/feeling", json={"feeling": 4}).status_code, 200)
        self.garmin.days[SLEEP] = [night("2026-11-24")]
        self.connect()
        self.sync.run_due()
        row = self.rows()["2026-11-24"]
        self.assertEqual((row.feeling, row.sleep_seconds), (4, 26400))

    def test_the_zones_become_targets_until_the_person_knows_better(self):
        self.garmin.days[ZONES] = [
            {
                "sport": "DEFAULT",
                **{f"zone{n}Floor": floor for n, floor in enumerate((95, 114, 133, 152, 171), start=1)},
                "maxHeartRateUsed": 190,
                "lactateThresholdHeartRateUsed": 170,
            }
        ]
        self.connect()
        self.sync.run_due()
        profile = {
            "hours_now": 4, "hours_peak": 6, "days": [1, 2, 3, 5, 6], "long_day": 6, "means": [{"modality": "run"}],
        }  # fmt: skip

        def aims(**thresholds) -> tuple[str | None, list[str]]:
            self.assertEqual(
                self.alex.put("/v1/plan/profile", json={**profile, "thresholds": thresholds}).status_code, 200
            )
            goal = {"sport": "running", "format": "10k", "day": "2027-04-11"}
            self.assertEqual(self.alex.put("/v1/plan/goal", json=goal).status_code, 200)
            sessions = self.alex.get("/v1/plan").json()["week"]["sessions"]
            read = self.alex.get(f"/v1/plan/sessions/{sessions[0]['id']}").json()
            return read["aims_from"], read["blocks"][0]["steps"][0]["aims"]

        source, words = aims()
        self.assertEqual((source, words[0]), ("garmin", "Puls bis 153"))
        self.assertEqual(aims(run_pace=285)[0], "both")
        source, words = aims(heart_rate=160)
        self.assertEqual((source, words[0]), ("own", "Puls bis 144"))
        with self.env.SessionLocal() as db:
            db.query(GarminLink).one().heart_zones = {"maxHeartRateUsed": 20}
            db.commit()
        with self.assertLogs("app.services.plan_service", logging.WARNING):
            self.assertIsNone(aims()[0])

    def test_deleting_the_account_deletes_the_nights(self):
        self.garmin.days[SLEEP] = [night("2026-11-24")]
        self.connect()
        self.sync.run_due()
        exported = self.alex.get("/v1/account/export.json").json()
        self.assertEqual(exported["days"][0]["sleep_seconds"], 26400)
        self.alex.patch(f"/v1/admin/users/{self.sam_id}", json={"role": "admin"})
        self.assertEqual(self.alex.request("DELETE", "/v1/account", json={"password": PASSWORD}).status_code, 204)
        self.assertEqual(self.rows(), {})


class ReadinessTests(UsersSetupMixin, unittest.TestCase):
    """Today is Tuesday, 24 November 2026."""

    def nights(self, *values: int | None, learning: bool = False) -> None:
        """The last nights, today's last."""
        with self.env.SessionLocal() as db:
            for back, value in enumerate(reversed(values)):
                db.add(
                    DailyValues(
                        user_id=self.alex_id, day=TODAY - timedelta(days=back), hrv=value, hrv_learning=learning
                    )
                )
            db.commit()

    def feel(self, feeling: int | None) -> dict:
        response = self.alex.put("/v1/recovery/feeling", json={"feeling": feeling})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def read(self) -> dict:
        return self.alex.get("/v1/recovery").json()

    def overview(self, day: str = "2026-11-24") -> dict | None:
        return self.alex.get(f"/v1/overview/today?date={day}").json()["readiness"]

    def plan(self, kind: str) -> None:
        """One session today, of the kind that is asked about."""
        from app.models.plan import PlanSession

        profile = {"hours_now": 5, "hours_peak": 6, "days": [1, 3, 5, 6], "long_day": 6, "means": [{"modality": "run"}]}
        self.alex.put("/v1/plan/profile", json=profile)
        self.alex.put("/v1/plan/goal", json={"sport": "running", "format": "10k", "day": "2027-04-11"})
        with self.env.SessionLocal() as db:
            row = db.query(PlanSession).order_by(PlanSession.day).first()
            row.day, row.kind, row.minutes = TODAY, kind, 80
            row.reps, row.rep_minutes = (3, 10) if kind == "threshold" else (0, 0)
            db.query(PlanSession).filter(PlanSession.id != row.id, PlanSession.day == TODAY).delete()
            db.commit()

    def test_nothing_known(self):
        found = self.read()
        self.assertEqual(found["readiness"], {"level": None, "feeling": None, "based_on": []})
        self.assertIsNone(found["suggestion"])
        self.assertEqual((found["hrv"]["nights"], found["hrv"]["needed"]), (0, 14))
        self.assertEqual([day["day"] for day in found["days"]][::6], ["2026-11-18", "2026-11-24"])
        self.assertIsNone(self.overview())

    def test_the_impression_alone(self):
        for feeling, level in ((1, "rest"), (2, "easy"), (3, "good"), (5, "good")):
            readiness = self.feel(feeling)["readiness"]
            self.assertEqual((readiness["level"], readiness["based_on"]), (level, ["feeling"]))
            self.assertEqual(self.overview(), {"level": level})
        self.assertIsNone(self.overview("2026-11-25"))
        self.assertIsNone(self.feel(None)["readiness"]["level"])
        self.assertEqual(self.alex.put("/v1/recovery/feeling", json={"feeling": 6}).status_code, 422)

    def test_too_few_nights_are_no_range(self):
        self.nights(*[55] * 13, learning=True)
        found = self.read()
        self.assertEqual((found["hrv"]["low"], found["hrv"]["nights"], found["hrv"]["learning"]), (None, 13, True))
        self.assertIsNone(found["readiness"]["level"])

    def test_a_low_week_counts_unless_one_feels_good(self):
        self.nights(*[60, 62] * 10, *[50] * 7)
        found = self.read()
        self.assertEqual((found["readiness"]["level"], found["readiness"]["based_on"]), ("easy", ["hrv"]))
        self.assertLess(found["hrv"]["week_mean"], found["hrv"]["low"])
        self.assertEqual(self.feel(3)["readiness"]["level"], "easy")
        self.assertEqual(self.feel(4)["readiness"]["level"], "good")

    def test_the_suggestion_changes_nothing_in_the_plan(self):
        self.plan("threshold")
        before = self.alex.get("/v1/plan").json()
        found = self.feel(2)["suggestion"]
        self.assertEqual((found["action"], found["notes"]), ("easier", ["hrv_no_baseline", "feeling_low"]))
        self.assertLessEqual(found["minutes"], 50)
        self.assertEqual(self.feel(1)["suggestion"]["action"], "rest")
        self.assertEqual(self.feel(4)["suggestion"]["action"], "keep")
        self.assertEqual(self.alex.get("/v1/plan").json(), before)
        self.alex.patch(f"/v1/plan/sessions/{found['session']['id']}", json={"state": "skipped"})
        self.assertIsNone(self.read()["suggestion"])

    def test_an_easy_session_stays(self):
        self.plan("easy")
        found = self.feel(2)["suggestion"]
        self.assertEqual((found["action"], found["minutes"]), ("keep", None))
        self.assertIn("feeling_low_easy_day", found["notes"])

    def test_everyone_has_their_own(self):
        self.feel(1)
        self.assertIsNone(self.sam.get("/v1/recovery").json()["readiness"]["level"])


if __name__ == "__main__":
    unittest.main()
