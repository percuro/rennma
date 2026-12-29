"""What stayed undone: the question after a break, and the one about yesterday's session."""

import unittest
from datetime import date, datetime, timedelta

from app.models.garmin import GarminLink
from app.models.plan import PlanSession, PlanWeek
from tests.test_health_entries import HealthTestCase
from tests.test_plan import GOAL, PROFILE


class GapsTestCase(HealthTestCase):
    """The plan leads to a race from Monday, 23 November 2026, on."""

    def until(self, day: str, **train) -> dict:
        """Trained on that day for the last time."""
        self.train(f"{day}T08:00:00", **train)
        return self.call("GET")

    def answer(self, last: str, restart: bool = False, status: int = 200):
        return self.call("POST", "/pause", {"last": last, "restart": restart}, status)

    def garmin(self, synced: datetime | None, **fields) -> None:
        with self.env.SessionLocal() as db:
            db.query(GarminLink).delete()
            db.add(
                GarminLink(
                    user_id=self.alex_id,
                    secret="x",
                    hint="x",
                    expires_on=date(2027, 11, 1),
                    last_sync_at=synced,
                    **fields,
                )
            )
            db.commit()


class PauseTests(GapsTestCase):
    def test_asked_from_ten_days_without_training_on(self):
        self.ready()
        self.assertIsNone(self.call("GET")["pause"], "nothing was ever trained")
        self.until("2026-11-26")
        self.to("2026-12-06")
        self.assertIsNone(self.call("GET")["pause"])
        self.to("2026-12-07")
        found = self.call("GET")["pause"]
        self.assertEqual(
            found, {"days": 10, "last": "2026-11-26", "over": False, "lighter": False, "hours": PROFILE["hours_now"]}
        )
        self.assertIsNone(self.call("GET", "?week=2026-11-30")["pause"], "only with the running week")

    def test_still_asked_right_after_the_first_training_again(self):
        self.ready()
        self.until("2026-11-26")
        self.to("2026-12-15")
        found = self.until("2026-12-14")["pause"]
        self.assertEqual((found["days"], found["last"], found["over"]), (17, "2026-11-26", True))
        self.to("2026-12-17")
        self.assertIsNotNone(self.call("GET")["pause"])
        self.to("2026-12-18")
        self.assertIsNone(self.call("GET")["pause"])

    def test_a_session_ticked_off_by_hand_is_training_too(self):
        plan = self.ready()
        first = plan["week"]["sessions"][0]
        self.call("PATCH", f"/sessions/{first['id']}", {"state": "done"})
        self.to(date.fromisoformat(first["day"]) + timedelta(days=12))
        self.assertEqual(self.call("GET")["pause"]["last"], first["day"])

    def test_going_on_is_remembered_and_changes_nothing(self):
        self.ready()
        self.until("2026-11-26")
        self.to("2026-12-09")
        self.call("POST", "/weeks", {"start": "2026-12-07"})
        before = self.call("GET")
        after = self.answer("2026-11-26")
        self.assertEqual({**before, "pause": None}, after)
        self.to("2026-12-12")
        self.assertIsNone(self.call("GET")["pause"])
        # The next one is another one
        self.until("2026-12-12")
        self.to("2026-12-24")
        self.assertEqual(self.call("GET")["pause"]["last"], "2026-12-12")

    def test_starting_anew_keeps_the_race_and_counts_from_this_week(self):
        self.ready()
        self.until("2026-11-26")
        self.to("2026-12-22")
        plan = self.answer("2026-11-26", restart=True)
        self.assertIsNone(plan["pause"])
        self.assertEqual((plan["goal"]["day"], plan["season"]["current"]), (GOAL["day"], 1))
        self.assertEqual(plan["season"]["weeks"][0]["start"], "2026-12-21")
        self.assertEqual(plan["week"]["number"], 1)
        self.assertLessEqual(plan["week"]["minutes_planned"], PROFILE["hours_now"] * 60 + 30)

    def test_weeks_without_a_race_become_the_ones_for_coming_back(self):
        self.call("PUT", "/profile", PROFILE)
        self.call("PUT", "/block", {"sport": "running", "focus": "threshold", "weeks": 8})
        self.until("2026-11-26")
        self.to("2026-12-10")
        plan = self.answer("2026-11-26", restart=True)
        block = plan["block"]
        self.assertEqual((block["focus"], block["start"], block["renews"]), ("return", "2026-12-07", False))
        self.assertEqual((plan["week"]["focus"], plan["pause"]), ("return", None))

    def test_another_day_for_the_race_is_an_answer(self):
        self.ready()
        self.until("2026-11-26")
        self.to("2026-12-10")
        self.call("PUT", "/goal", {**GOAL, "day": "2027-05-16"})
        self.assertIsNone(self.call("GET")["pause"])

    def test_the_answer_is_for_the_break_that_was_shown(self):
        self.ready()
        self.until("2026-11-26")
        self.to("2026-12-10")
        self.assertEqual(self.error("POST", "/pause", {"last": "2026-11-20", "restart": True}, 409), "pause_answered")
        self.answer("2026-11-26")
        self.assertEqual(self.error("POST", "/pause", {"last": "2026-11-26", "restart": True}, 409), "pause_answered")

    def test_what_is_entered_has_its_own_questions(self):
        self.ready()
        self.until("2026-11-26")
        self.to("2026-12-10")
        self.assertIsNotNone(self.call("GET")["pause"])
        entry = self.ill("mild", "2026-12-05")
        self.assertIsNone(self.call("GET")["pause"], "ill today")
        well = {"kind": "illness", "start": "2026-12-05", "severity": "mild", "well_on": "2026-12-10"}
        self.entries("PUT", f"/{entry}", well)
        self.assertIsNone(self.call("GET")["pause"], "only eight of the days without a reason")
        self.entries("DELETE", f"/{entry}")
        self.assertIsNotNone(self.call("GET")["pause"])
        self.hurt("2026-12-10", run="no")
        self.assertIsNone(self.call("GET")["pause"], "injured today")

    def test_a_watch_that_did_not_sync_is_no_break(self):
        self.ready()
        self.until("2026-11-26")
        self.to("2026-12-10")
        self.garmin(None)
        self.assertIsNone(self.call("GET")["pause"])
        self.garmin(datetime(2026, 12, 4, 12))
        self.assertIsNone(self.call("GET")["pause"])
        self.garmin(datetime(2026, 12, 10, 9))
        self.assertIsNotNone(self.call("GET")["pause"])

    def test_no_break_from_a_plan_that_was_not_there(self):
        self.train("2026-11-05T08:00:00")
        self.assertIsNone(self.ready()["pause"])


class MissedTests(GapsTestCase):
    def setUp(self):
        super().setUp()
        self.ready()
        with self.env.SessionLocal() as db:
            db.query(PlanSession).delete()
            db.commit()
        # Training days are Tuesday, Wednesday, Thursday, Saturday and Sunday
        self.train("2026-11-24T07:00:00", minutes=30)

    def plan(self, *sessions: tuple[str, str, str]) -> list[int]:
        """(day, modality, kind); the ids in the same order"""
        with self.env.SessionLocal() as db:
            week = db.query(PlanWeek).one()
            rows = [
                PlanSession(
                    user_id=self.alex_id,
                    uid=f"{day}-{modality}-{kind}",
                    week=week,
                    day=date.fromisoformat(day),
                    planned_day=date.fromisoformat(day),
                    modality=modality,
                    group=modality,
                    kind=kind,
                    minutes=45,
                    zone_low=45,
                    zone_mid=0,
                    zone_high=0,
                    reps=0,
                    rep_minutes=0,
                    indoor=False,
                    tags=[],
                    why=[],
                    changed_at=datetime(2026, 11, 24),
                )
                for day, modality, kind in sessions
            ]
            db.add_all(rows)
            db.commit()
            return [row.id for row in rows]

    def missed(self) -> tuple[str, str | None] | None:
        found = self.call("GET")["missed"]
        return found and (found["session"]["modality"], found["move_to"])

    def test_the_next_free_day_to_train_on(self):
        self.plan(("2026-11-25", "run", "easy"), ("2026-11-26", "bike", "easy"))
        self.assertIsNone(self.missed(), "the day is not over")
        self.to("2026-11-26")
        self.assertEqual(self.missed(), ("run", "2026-11-28"))
        self.to("2026-11-27")
        self.assertEqual(self.missed(), ("bike", "2026-11-28"))
        self.to("2026-11-28")
        self.assertIsNone(self.missed(), "only asked on the day after")

    def test_moved_left_out_or_done_it_is_not_asked_about_again(self):
        for change in ({"day": "2026-11-28"}, {"state": "skipped"}, {"state": "done"}):
            with self.subTest(change):
                self.to("2026-11-24")
                with self.env.SessionLocal() as db:
                    db.query(PlanSession).delete()
                    db.commit()
                [run] = self.plan(("2026-11-25", "run", "easy"))
                self.to("2026-11-26")
                self.assertIsNotNone(self.missed())
                self.call("PATCH", f"/sessions/{run}", change)
                self.assertIsNone(self.missed())

    def test_a_hard_one_never_beside_another_hard_one(self):
        self.plan(("2026-11-25", "run", "intervals"), ("2026-11-29", "run", "threshold"))
        self.to("2026-11-26")
        self.assertEqual(self.missed(), ("run", "2026-11-26"))
        self.to("2026-11-27")
        self.assertIsNone(self.missed())

    def test_a_hard_one_without_a_day_for_it(self):
        self.plan(
            ("2026-11-25", "run", "intervals"), ("2026-11-26", "bike", "easy"), ("2026-11-29", "run", "threshold")
        )
        self.to("2026-11-26")
        self.assertEqual(self.missed(), ("run", None))

    def test_the_hardest_of_several_and_never_a_race(self):
        self.plan(("2026-11-25", "strength", "strength"), ("2026-11-25", "run", "threshold"))
        self.to("2026-11-26")
        self.assertEqual(self.missed()[0], "run")
        with self.env.SessionLocal() as db:
            db.query(PlanSession).update({"kind": "race"})
            db.commit()
        self.assertIsNone(self.missed())

    def test_on_monday_the_old_week_is_over(self):
        self.plan(("2026-11-29", "run", "long"))
        self.train("2026-11-28T08:00:00", group="bike")
        self.to("2026-11-30")
        self.assertEqual(self.missed(), ("run", None))

    def test_not_while_ill_not_unsynced_and_not_day_after_day(self):
        self.plan(("2026-11-25", "run", "easy"))
        self.to("2026-11-26")
        self.garmin(datetime(2026, 11, 25, 20))
        self.assertIsNone(self.missed(), "it may only not be here yet")
        self.garmin(datetime(2026, 11, 26, 6))
        self.assertIsNotNone(self.missed())
        entry = self.ill("mild", "2026-11-25")
        self.assertIsNone(self.missed())
        self.entries("DELETE", f"/{entry}")
        with self.env.SessionLocal() as db:
            db.query(PlanSession).update({"day": date(2026, 11, 30)})
            db.commit()
        self.to("2026-12-01")
        self.garmin(datetime(2026, 12, 1, 6))
        self.assertIsNone(self.missed(), "nothing was trained for a week")


if __name__ == "__main__":
    unittest.main()
