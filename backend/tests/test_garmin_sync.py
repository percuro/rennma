"""The import: everything once, resumable, and never more deleted than Garmin deleted."""

import unittest
from datetime import date, datetime, timedelta
from unittest import mock

import httpx

from app.models.activity import Activity
from app.models.garmin import GarminLink
from app.services import garmin_activities, garmin_sync
from app.services.activity_groups import group_of
from app.services.garmin_sync import GarminSync
from tests.garmin_fake import KEY, GarminFake, activity
from tests.support import PASSWORD, UsersSetupMixin

TODAY = date(2026, 11, 24)


class ReadTests(unittest.TestCase):
    def test_reads_what_is_there(self):
        row = garmin_activities.read(
            activity(7, "2026-11-24 17:42:00", "indoor_cycling", avgPower=180.2, normPower=201.0)
        )
        self.assertEqual((row["garmin_id"], row["group"], row["day"]), (7, "bike", TODAY))
        self.assertEqual((row["seconds"], row["meters"], row["heart_rate"]), (3600, 10000.0, 142))
        self.assertEqual([row[f"zone{n}"] for n in range(1, 6)], [300, 2400, 800, 100, 0])
        self.assertEqual((row["power"], row["normalized_power"], row["load"]), (180, 201, 80.4))

    def test_place_and_title_are_left_out(self):
        row = garmin_activities.read(activity(7, "2026-11-24 17:42:00"))
        self.assertNotIn("Musterstadt", repr(row))
        self.assertNotIn("48.12", repr(row))
        self.assertEqual(set(row) - {column.key for column in Activity.__mapper__.column_attrs}, set())

    def test_old_activities_have_fewer_fields(self):
        row = garmin_activities.read({"activityId": 1, "startTimeLocal": "2019-05-01 08:00:00", "duration": 1800.0})
        self.assertEqual((row["type_key"], row["group"], row["seconds"]), ("other", "other", 1800))
        for column in ("meters", "heart_rate", "zone1", "zone5", "load", "power", "started_at", "sets"):
            self.assertIsNone(row[column], column)

    def test_zero_is_not_measured(self):
        zones = {f"hrTimeInZone_{n}": 0.0 for n in range(1, 6)}
        row = garmin_activities.read(activity(1, "2026-11-24 08:00:00", distance=0.0, averageHR=None, **zones))
        self.assertEqual((row["meters"], row["heart_rate"], row["zone1"], row["zone5"]), (None, None, None, None))

    def test_odd_entries(self):
        for entry in ({}, {"activityId": 1}, {"activityId": "1", "startTimeLocal": "2026-11-24 08:00:00"}):
            self.assertIsNone(garmin_activities.read(entry))
        odd = activity(1, "2026-11-24 08:00:00", duration="long", distance=float("nan"), activityType=None)
        row = garmin_activities.read(odd)
        self.assertEqual((row["seconds"], row["meters"], row["type_key"]), (0, None, "other"))

    def test_groups(self):
        for kind, parent, group in (
            ("running", 17, "run"),
            ("trail_running", 1, "run"),
            ("skate_skiing_ws", 165, "run"),
            ("cross_country_skiing_ws", 165, "run"),
            ("backcountry_skiing", 165, "other"),
            ("cycling", 17, "bike"),
            ("virtual_ride", 2, "bike"),
            ("swimming", 17, "swim"),
            ("open_water_swimming", 26, "swim"),
            ("strength_training", 29, "strength"),
            ("hiit", 29, "other"),
            ("bouldering", 29, "other"),
            ("something_new", None, "other"),
        ):
            self.assertEqual(group_of(kind, parent), group, kind)


class SyncTestCase(UsersSetupMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.garmin: GarminFake = self.env.garmin
        self.now = datetime(2026, 11, 24, 12)
        self.slept: list[float] = []
        self.sync = GarminSync(
            self.env.SessionLocal,
            lambda: self.now,
            lambda: self.now.date(),
            lambda: self.now.time(),
            transport=self.garmin.transport,
            sleep=self.slept.append,
        )
        # The API's clock: what it stores as "now" has to fit the clock of the sync
        for module in ("app.services.garmin_service.utcnow",):
            patch = mock.patch(module, lambda: self.now)
            patch.start()
            self.addCleanup(patch.stop)

    def connect(self, client=None) -> None:
        response = (client or self.alex).put("/v1/garmin/key", json={"key": KEY, "expires_on": "2027-02-24"})
        self.assertEqual(response.status_code, 200, response.text)

    def later(self, **delta) -> None:
        self.now += timedelta(**delta)

    def state(self) -> dict:
        return self.alex.get("/v1/garmin").json()

    def numbers(self) -> list[int]:
        with self.env.SessionLocal() as db:
            return sorted(number for (number,) in db.query(Activity.garmin_id))


def daily(count: int, last: date = TODAY, first_number: int = 1) -> list[dict]:
    """One activity a day, going back from `last`."""
    return [activity(first_number + n, f"{last - timedelta(days=n)} 07:00:00") for n in range(count)]


class ImportTests(SyncTestCase):
    def test_imports_everything_page_by_page(self):
        self.garmin.activities = daily(250)
        self.connect()
        self.assertEqual(self.sync.run_due(), 1)
        self.assertEqual(self.numbers(), list(range(1, 251)))
        state = self.state()
        self.assertEqual((state["activities"], state["importing"], state["busy"]), (250, False, False))
        self.assertEqual((state["first_day"], state["error"]), (str(TODAY - timedelta(days=249)), None))
        self.assertEqual(state["last_sync_at"], "2026-11-24T12:00:00")
        # One request a second: a pause before every one but the first
        self.assertEqual(self.slept, [1.0] * (len(self.garmin.asked) + len(self.garmin.asked_days) - 1))

    def test_nothing_at_garmin(self):
        self.connect()
        self.sync.run_due()
        state = self.state()
        self.assertEqual((state["activities"], state["importing"], state["error"]), (0, False, None))

    def test_goes_on_after_an_interruption(self):
        self.garmin.activities = daily(350)
        self.connect()
        # The recent days and one page arrive, then Garmin is gone
        self.garmin.instead = [None, None, httpx.ReadTimeout("slow")]
        with self.assertLogs("app.services.garmin_sync", "WARNING"):
            self.sync.run_due()
        state = self.state()
        self.assertEqual((state["error"], state["importing"], state["busy"]), ("garmin_unavailable", True, False))
        half = len(self.numbers())
        self.assertTrue(100 <= half < 350, half)
        # Not at once again …
        self.assertEqual(self.sync.run_due(), 0)
        # … but later, from where it stopped
        self.later(minutes=11)
        self.garmin.asked.clear()
        self.sync.run_due()
        self.assertEqual(self.numbers(), list(range(1, 351)))
        # The second request goes on at the oldest day that is here, not at the start
        self.assertEqual(self.garmin.asked[1]["endDate"], str(TODAY - timedelta(days=half - 1)))
        self.assertIsNone(self.state()["error"])

    def test_a_restart_in_the_middle_is_picked_up_at_once(self):
        self.garmin.activities = daily(20)
        self.connect()
        self.sync.run_due()
        self.later(hours=3)
        with self.env.SessionLocal() as db:
            # As a killed process leaves it: begun, neither finished nor failed
            db.query(GarminLink).one().last_attempt_at = self.now
            db.commit()
        self.assertTrue(self.state()["busy"])
        self.assertEqual(self.sync.run_due(), 1)
        self.assertFalse(self.state()["busy"])

    def test_a_long_history_leaves_room_for_others(self):
        self.garmin.activities = daily(330)
        self.connect()
        with mock.patch.object(garmin_sync, "PAGES_PER_RUN", 2):
            self.sync.run_due()
            self.assertTrue(self.state()["importing"])
            self.assertLess(len(self.numbers()), 330)
            self.sync.run_due()
        self.assertEqual(len(self.numbers()), 330)

    def test_more_than_a_page_on_one_day(self):
        self.garmin.activities = [activity(n, f"2025-05-01 {n // 60:02}:{n % 60:02}:00") for n in range(1, 231)]
        self.connect()
        self.sync.run_due()
        self.assertEqual(len(self.numbers()), 230)

    def test_two_people_do_not_mix(self):
        self.garmin.activities = daily(3)
        self.connect()
        self.sync.run_due()
        self.connect(self.sam)
        self.sync.run_due()
        with self.env.SessionLocal() as db:
            self.assertEqual(db.query(Activity).filter_by(user_id=self.sam_id).count(), 3)
            self.assertEqual(db.query(Activity).filter_by(user_id=self.alex_id).count(), 3)


class LaterSyncTests(SyncTestCase):
    def setUp(self):
        super().setUp()
        self.garmin.activities = daily(30)
        self.connect()
        self.sync.run_due()
        self.garmin.asked.clear()

    def test_every_two_hours_only_the_last_days(self):
        self.later(minutes=119)
        self.assertEqual(self.sync.run_due(), 0)
        self.later(minutes=1)
        self.garmin.activities.append(activity(99, "2026-11-24 13:00:00"))
        self.assertEqual(self.sync.run_due(), 1)
        self.assertIn(99, self.numbers())
        self.assertEqual([(q["startDate"], q["endDate"]) for q in self.garmin.asked], [("2026-11-10", "2026-11-25")])
        # The token that proved the key when it was entered still holds
        self.assertEqual(self.garmin.tokens_given, 1)

    def test_changes_are_taken_over_not_doubled(self):
        self.garmin.activities[0]["distance"] = 12345.0
        self.later(hours=2)
        self.sync.run_due()
        self.assertEqual(len(self.numbers()), 30)
        with self.env.SessionLocal() as db:
            self.assertEqual(db.query(Activity).filter_by(garmin_id=1).one().meters, 12345.0)

    def test_deleted_at_garmin_goes_after_the_second_look(self):
        del self.garmin.activities[2]
        self.later(hours=2)
        self.sync.run_due()
        self.assertIn(3, self.numbers())
        self.later(hours=2)
        self.sync.run_due()
        self.assertNotIn(3, self.numbers())
        self.assertEqual(len(self.numbers()), 29)

    def test_one_empty_answer_deletes_nothing(self):
        self.garmin.instead = [httpx.Response(200, json=[])]
        self.later(hours=2)
        self.sync.run_due()
        self.later(hours=2)
        self.sync.run_due()
        self.assertEqual(len(self.numbers()), 30)
        with self.env.SessionLocal() as db:
            self.assertEqual(db.query(Activity).filter(Activity.missing_since.is_not(None)).count(), 0)

    def test_older_ones_are_never_deleted(self):
        self.garmin.activities = self.garmin.activities[:14]
        for _ in range(3):
            self.later(hours=2)
            self.sync.run_due()
        # Of the 15 days looked at, the first may be cut elsewhere and is left alone
        self.assertEqual(len(self.numbers()), 30)

    def test_sync_now(self):
        self.later(minutes=5)
        self.assertEqual(self.sync.run_due(), 0)
        response = self.alex.post("/v1/garmin/sync")
        self.assertEqual((response.status_code, response.json()["busy"]), (202, True))
        self.assertEqual(self.sync.run_due(), 1)
        self.assertFalse(self.state()["busy"])
        # Right afterwards there is nothing to fetch
        self.assertFalse(self.alex.post("/v1/garmin/sync").json()["busy"])
        self.assertEqual(self.sync.run_due(), 0)


class TroubleTests(SyncTestCase):
    def test_a_token_that_ended_early_is_replaced(self):
        self.garmin.activities = daily(3)
        self.connect()
        self.garmin.tokens.clear()
        self.sync.run_due()
        self.assertEqual((len(self.numbers()), self.garmin.tokens_given), (3, 2))

    def test_a_token_near_its_end_is_not_used(self):
        self.garmin.token_hours = 0
        self.connect()
        self.sync.run_due()
        self.assertGreater(self.garmin.tokens_given, 1)

    def test_a_deleted_key_stops_everything(self):
        self.garmin.activities = daily(3)
        self.connect()
        self.garmin.keys.clear()
        self.garmin.tokens.clear()
        self.sync.run_due()
        state = self.state()
        self.assertEqual((state["state"], state["error"], state["busy"]), ("refused", "garmin_key_refused", False))
        self.later(days=1)
        self.assertEqual(self.sync.run_due(), 0)
        # A new key puts it right
        self.garmin.keys.add(KEY)
        self.connect()
        self.sync.run_due()
        self.assertEqual((self.state()["state"], len(self.numbers())), ("ok", 3))

    def test_a_key_past_its_date_is_not_used(self):
        self.connect()
        self.now = datetime(2027, 2, 25, 12)
        self.assertEqual(self.sync.run_due(), 0)

    def test_asked_too_often(self):
        self.connect()
        self.garmin.instead = [httpx.Response(429, headers={"Retry-After": "3600"})]
        self.sync.run_due()
        self.assertEqual(self.state()["error"], "garmin_limited")
        # Not even on request before the time is up
        self.later(minutes=50)
        self.alex.post("/v1/garmin/sync")
        self.assertEqual(self.sync.run_due(), 0)
        self.later(minutes=11)
        self.assertEqual(self.sync.run_due(), 1)
        self.assertIsNone(self.state()["error"])

    def test_asking_again_after_garmin_was_away(self):
        self.connect()
        self.garmin.instead = [httpx.Response(503)]
        with self.assertLogs("app.services.garmin_sync", "WARNING"):
            self.sync.run_due()
        self.later(minutes=1)
        self.assertEqual(self.sync.run_due(), 0)
        self.assertTrue(self.alex.post("/v1/garmin/sync").json()["busy"])
        self.assertEqual(self.sync.run_due(), 1)
        self.assertIsNone(self.state()["error"])

    def test_answers_nobody_can_read(self):
        self.connect()
        for answer in (
            httpx.Response(200, text="<html>maintenance</html>"),
            httpx.Response(200, json={"message": "changed"}),
            httpx.Response(400),
        ):
            self.garmin.instead = [answer]
            self.later(hours=1)
            with self.assertLogs("app.services.garmin_sync", "WARNING"):
                self.sync.run_due()
            self.assertEqual(self.state()["error"], "garmin_unexpected")

    def test_a_lost_secrets_key(self):
        self.connect()
        with mock.patch.dict("os.environ", {"SECRETS_KEY": "YW5vdGhlci1rZXktb2YtMzItYnl0ZXMtZm9yLXRlc3Q="}):
            self.sync.run_due()
        state = self.state()
        self.assertEqual((state["state"], state["error"]), ("refused", "garmin_key_unreadable"))

    def test_nothing_of_a_person_gets_into_the_log(self):
        self.garmin.activities = daily(3)
        self.connect()
        with (
            mock.patch.object(garmin_sync.garmin_activities, "read", side_effect=RuntimeError("broken")),
            self.assertLogs("app.services.garmin_sync", "ERROR") as logs,
        ):
            self.sync.run_due()
        text = "\n".join(logs.output)
        self.assertNotIn("Musterstadt", text)
        self.assertNotIn(KEY, text)
        self.assertEqual(self.state()["error"], "garmin_failed")

    def test_the_key_is_removed_while_garmin_answers(self):
        self.garmin.activities = daily(3)
        self.connect()
        self.garmin.meanwhile = lambda: self.alex.delete("/v1/garmin/key")
        self.sync.run_due()
        self.assertEqual((self.numbers(), self.state()["state"]), ([], "none"))

    def test_the_account_is_deleted_while_garmin_answers(self):
        self.garmin.activities = daily(3)
        self.connect(self.sam)
        self.garmin.meanwhile = lambda: self.sam.request("DELETE", "/v1/account", json={"password": PASSWORD})
        self.sync.run_due()
        self.assertEqual(self.numbers(), [])

    def test_a_deactivated_account_is_left_alone(self):
        self.connect(self.sam)
        self.alex.patch(f"/v1/admin/users/{self.sam_id}", json={"is_active": False})
        self.assertEqual(self.sync.run_due(), 0)


class DeletionTests(SyncTestCase):
    def test_deleting_the_account_deletes_what_was_trained(self):
        self.garmin.activities = daily(3)
        self.connect(self.sam)
        self.sync.run_due()
        export = self.sam.get("/v1/account/export.json").json()
        self.assertEqual(len(export["activities"]), 3)
        self.assertEqual(export["activities"][-1]["day"], "2026-11-24")
        self.assertEqual(self.sam.request("DELETE", "/v1/account", json={"password": PASSWORD}).status_code, 204)
        with self.env.SessionLocal() as db:
            self.assertEqual((db.query(Activity).count(), db.query(GarminLink).count()), (0, 0))

    def test_removing_the_key_keeps_what_was_trained(self):
        self.garmin.activities = daily(3)
        self.connect()
        self.sync.run_due()
        self.alex.delete("/v1/garmin/key")
        self.assertEqual((self.state()["state"], self.state()["activities"]), ("none", 3))


if __name__ == "__main__":
    unittest.main()
