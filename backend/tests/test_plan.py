"""The training plan: goal and profile, making weeks, moving and skipping, planned against done."""

import unittest
from datetime import date, datetime, timedelta

from fastapi.testclient import TestClient

from app.api.dependencies.clock import FixedClock
from app.main import app
from app.models.activity import Activity
from app.models.plan import PlanSession, PlanWeek
from app.services import rule_texts
from app.services.plan_service import make_due_weeks
from app.services.plan_weeks import PlanWeeks
from app.services.planning import Rules
from tests.support import PASSWORD, UsersSetupMixin

GOAL = {"sport": "running", "format": "half", "day": "2027-04-11", "name": "Stadtlauf"}
PROFILE = {
    "hours_now": 4,
    "hours_peak": 7,
    "days": [1, 2, 3, 5, 6],
    "long_day": 6,
    "means": [
        {"modality": "run"},
        {"modality": "bike", "max_sessions": 1},
        {"modality": "xc_skate", "months": [12, 1, 2]},
        {"modality": "strength"},
    ],
    "thresholds": {"heart_rate": 168, "run_pace": 285},
}
NOW = datetime(2026, 11, 24, 12)


class PlanTestCase(UsersSetupMixin, unittest.TestCase):
    """Today is Tuesday, 24 November 2026."""

    def call(self, method: str, path: str = "", json=None, status: int = 200, client=None):
        response = (client or self.alex).request(method, f"/v1/plan{path}", json=json)
        self.assertEqual(response.status_code, status, response.text)
        return response.json() if response.content else None

    def ready(self, **goal) -> dict:
        self.call("PUT", "/profile", PROFILE)
        self.call("PUT", "/goal", {**GOAL, **goal})
        return self.call("GET")

    def train(self, start: str, group: str = "run", minutes: int = 60, type_key: str = "running", **fields) -> int:
        started = datetime.fromisoformat(start)
        with self.env.SessionLocal() as db:
            row = Activity(
                user_id=self.alex_id,
                garmin_id=db.query(Activity).count() + 1,
                type_key=type_key,
                group=group,
                started_local=started,
                day=started.date(),
                seconds=minutes * 60,
                **fields,
            )
            db.add(row)
            db.commit()
            return row.id

    def error(self, method: str, path: str, json, status: int) -> str:
        detail = self.call(method, path, json, status)["detail"]
        return detail["code"]


class SetupTests(PlanTestCase):
    def test_nothing_yet(self):
        plan = self.call("GET")
        self.assertEqual((plan["goal"], plan["has_profile"], plan["season"], plan["week"]), (None, False, None, None))
        self.assertFalse(plan["can_make"])
        setup = self.call("GET", "/setup")
        self.assertEqual((setup["goal"], setup["profile"]), (None, None))
        self.assertIn("olympic", setup["sports"]["triathlon"])
        self.assertEqual(self.error("POST", "/weeks", {"start": "2026-11-23"}, 409), "plan_not_ready")

    def test_goal_and_profile_make_the_running_week(self):
        self.call("PUT", "/goal", GOAL)
        self.assertIsNone(self.call("GET")["week"])
        setup = self.call("PUT", "/profile", PROFILE)
        self.assertEqual(setup["goal"]["days_left"], 138)
        self.assertEqual(setup["profile"]["thresholds"]["run_pace"], 285)
        plan = self.call("GET")
        self.assertEqual((plan["season"]["current"], len(plan["season"]["weeks"])), (1, 20))
        self.assertTrue(plan["season"]["weeks"][-1]["race"])
        week = plan["week"]
        self.assertEqual((week["start"], week["end"], week["number"]), ("2026-11-23", "2026-11-29", 1))
        # Nothing on Monday: it was over before there was a plan
        self.assertGreaterEqual(min(s["day"] for s in week["sessions"]), "2026-11-24")
        self.assertEqual({s["state"] for s in week["sessions"]}, {"planned"})
        self.assertEqual(week["minutes_planned"], sum(s["minutes"] for s in week["sessions"]))
        self.assertIn("2026-11-23", [w["start"] for w in plan["season"]["weeks"] if w["made"]])

    def test_a_goal_without_a_name_is_called_by_its_distance(self):
        self.assertEqual(self.call("PUT", "/goal", {**GOAL, "name": " "})["goal"]["name"], "Halbmarathon")

    def test_what_is_refused(self):
        self.assertEqual(self.error("PUT", "/goal", {**GOAL, "format": "olympic"}, 422), "goal_unknown")
        for day in ("2026-11-24", "2029-01-01"):
            self.assertEqual(self.error("PUT", "/goal", {**GOAL, "day": day}, 422), "goal_day_out_of_range")
        for change in (
            {"days": []},
            {"days": [7]},
            {"long_day": 0},
            {"hours_peak": 3},
            {"means": []},
            {"means": [{"modality": "strength"}]},
            {"means": [{"modality": "run"}, {"modality": "run"}]},
            {"means": [{"modality": "other"}]},
            {"means": [{"modality": "run", "months": [13]}]},
            {"means": [{"modality": "run", "min_sessions": 3, "max_sessions": 2}]},
            {"thresholds": {"heart_rate": 30}},
        ):
            self.call("PUT", "/profile", {**PROFILE, **change}, 422)

    def test_a_threshold_keeps_its_day_until_it_changes_and_gets_old(self):
        self.ready()
        self.env.today = date(2027, 3, 1)
        self.call("PUT", "/profile", {**PROFILE, "hours_peak": 8})
        self.env.today = date(2027, 6, 1)
        profile = self.call("GET", "/setup")["profile"]
        self.assertEqual(profile["stale"], ["run_pace"])
        self.call("PUT", "/profile", {**PROFILE, "thresholds": {"run_pace": 280}})
        self.assertEqual(self.call("GET", "/setup")["profile"]["stale"], [])

    def test_everyone_has_their_own(self):
        plan = self.ready()
        session = plan["week"]["sessions"][0]["id"]
        self.assertIsNone(self.call("GET", client=self.sam)["goal"])
        self.call("GET", f"/sessions/{session}", status=404, client=self.sam)
        self.call("PATCH", f"/sessions/{session}", {"state": "skipped"}, 404, client=self.sam)
        self.call("GET", f"/sessions/{session}/workout?device=garmin", status=404, client=self.sam)

    def test_a_new_number_of_hours_counts_from_now_on(self):
        self.ready()
        self.env.today = date(2026, 12, 15)
        self.assertEqual(self.call("GET")["season"]["current"], 4)
        self.call("PUT", "/profile", {**PROFILE, "hours_peak": 8})
        self.assertEqual(self.call("GET")["season"]["current"], 4)
        self.call("PUT", "/profile", {**PROFILE, "hours_now": 5})
        self.assertEqual(self.call("GET")["season"]["current"], 1)


class WeekTests(PlanTestCase):
    def sessions(self, week: str = "2026-11-24") -> list[dict]:
        return self.call("GET", f"?week={week}")["week"]["sessions"]

    def test_done_by_day_and_sport(self):
        sessions = self.ready()["week"]["sessions"]
        run = next(s for s in sessions if s["group"] == "run")
        activity = self.train(f"{run['day']}T07:00:00", minutes=41)
        extra = self.train(f"{run['day']}T19:00:00", "swim", 30, "lap_swimming")
        plan = self.call("GET")
        done = next(s for s in plan["week"]["sessions"] if s["id"] == run["id"])
        self.assertEqual((done["state"], done["activity"]["id"]), ("done", activity))
        self.assertEqual([a["id"] for a in plan["extra"]], [extra])
        self.assertEqual(plan["week"]["minutes_done"], 71)
        self.assertEqual([s["state"] for s in plan["week"]["sessions"] if s["id"] != run["id"]].count("done"), 0)

    def test_the_longest_goes_with_the_longest(self):
        sessions = self.ready()["week"]["sessions"]
        runs = [s for s in sessions if s["group"] == "run"]
        first, second = sorted(runs, key=lambda s: s["minutes"])[0], sorted(runs, key=lambda s: s["minutes"])[-1]
        self.call("PATCH", f"/sessions/{first['id']}", {"day": second["day"]})
        self.train(f"{second['day']}T07:00:00", minutes=20)
        long = self.train(f"{second['day']}T17:00:00", minutes=90)
        states = {s["id"]: s for s in self.sessions()}
        self.assertEqual(states[second["id"]]["activity"]["id"], long)
        self.assertEqual(states[first["id"]]["state"], "done")

    def test_move_skip_tick_off_and_take_back(self):
        session = self.ready()["week"]["sessions"][0]
        path = f"/sessions/{session['id']}"
        moved = self.call("PATCH", path, {"day": "2026-11-27"})
        self.assertEqual((moved["day"], moved["moved"]), ("2026-11-27", True))
        self.assertEqual(self.error("PATCH", path, {"day": "2026-11-30"}, 422), "session_other_week")
        self.assertEqual(self.call("PATCH", path, {"state": "skipped"})["state"], "skipped")
        self.assertEqual(self.call("PATCH", path, {"state": "planned"})["state"], "planned")
        before = self.call("GET")["week"]["minutes_done"]
        self.assertEqual(self.call("PATCH", path, {"state": "done"})["state"], "done")
        self.assertEqual(self.call("GET")["week"]["minutes_done"], before + session["minutes"])
        self.assertEqual(self.error("PATCH", path, {"day": "2026-11-28"}, 409), "session_done")

    def test_skipped_does_not_count_and_is_not_matched(self):
        session = next(s for s in self.ready()["week"]["sessions"] if s["group"] == "run")
        planned = self.call("GET")["week"]["minutes_planned"]
        self.call("PATCH", f"/sessions/{session['id']}", {"state": "skipped"})
        activity = self.train(f"{session['day']}T07:00:00")
        plan = self.call("GET")
        self.assertEqual(plan["week"]["minutes_planned"], planned - session["minutes"])
        self.assertEqual([a["id"] for a in plan["extra"]], [activity])

    def test_making_the_week_anew_keeps_what_was_done_moved_or_skipped(self):
        # Trained before, so the run of this week does not change what the planner goes by
        for days in range(2, 21, 2):
            self.train(f"{date(2026, 11, 23) - timedelta(days=days)}T07:00:00", minutes=90)
        sessions = self.ready()["week"]["sessions"]
        self.assertGreaterEqual(len(sessions), 4)
        moved, skipped = sessions[1], sessions[2]
        done = next(s for s in sessions if s["group"] == "run" and s not in (moved, skipped))
        self.train(f"{done['day']}T07:00:00", minutes=done["minutes"])
        self.call("PATCH", f"/sessions/{moved['id']}", {"day": "2026-11-27"})
        self.call("PATCH", f"/sessions/{skipped['id']}", {"state": "skipped"})
        again = self.call("POST", "/weeks", {"start": "2026-11-23"})["week"]["sessions"]
        ids = {s["id"]: s for s in again}
        self.assertEqual(ids[moved["id"]]["day"], "2026-11-27")
        self.assertEqual(ids[skipped["id"]]["state"], "skipped")
        self.assertEqual(ids[done["id"]]["state"], "done")
        # Each of them stands for the one it was made from: the week does not grow
        self.assertEqual(
            sorted((s["modality"], s["kind"]) for s in again), sorted((s["modality"], s["kind"]) for s in sessions)
        )

    def test_a_missed_session_stays_missed(self):
        first = self.ready()["week"]["sessions"][0]
        self.env.today = date(2026, 11, 27)
        before = self.sessions()
        self.call("POST", "/weeks", {"start": "2026-11-23"})
        after = self.sessions()
        self.assertEqual(next(s["state"] for s in after if s["id"] == first["id"]), "missed")
        self.assertEqual(len(after), len(before))
        self.assertEqual(
            self.error("PATCH", f"/sessions/{first['id']}", {"day": "2026-12-01"}, 422), "session_other_week"
        )

    def test_only_this_week_and_the_next(self):
        self.ready()
        self.assertIsNotNone(self.call("POST", "/weeks", {"start": "2026-11-30"})["week"])
        for start in ("2026-11-16", "2026-12-07", "2026-11-24"):
            self.assertEqual(self.error("POST", "/weeks", {"start": start}, 409), "week_not_open")

    def test_two_hard_days_in_a_row_are_named(self):
        self.ready()
        self.assertFalse(self.call("GET")["week"]["hard_in_a_row"])
        with self.env.SessionLocal() as db:
            rows = db.query(PlanSession).order_by(PlanSession.day).all()[:2]
            for row, day in zip(rows, (25, 26), strict=True):
                row.day, row.kind = date(2026, 11, day), "threshold"
            db.commit()
        self.assertTrue(self.call("GET")["week"]["hard_in_a_row"])

    def test_what_was_trained_sets_the_measure(self):
        # An hour a week and no run longer than 30 minutes: the week follows, not the wish
        for days in range(1, 22, 3):
            self.train(f"{date(2026, 11, 23) - timedelta(days=days)}T07:00:00", minutes=30)
        # Skiing does not make a longer run safe
        self.train("2026-11-20T10:00:00", minutes=200, type_key="skate_skiing_ws")
        week = self.ready()["week"]
        self.assertLessEqual(max(s["minutes"] for s in week["sessions"] if s["modality"] == "run"), 33)

    def test_a_goal_that_is_removed_takes_what_lies_ahead(self):
        sessions = self.ready()["week"]["sessions"]
        run = next(s for s in sessions if s["group"] == "run")
        self.train(f"{run['day']}T07:00:00")
        self.call("DELETE", "/goal", status=204)
        plan = self.call("GET")
        self.assertIsNone(plan["goal"])
        self.assertEqual([s["id"] for s in plan["week"]["sessions"]], [run["id"]])

    def test_an_earlier_goal_clears_the_weeks_after_it(self):
        self.ready()
        self.call("POST", "/weeks", {"start": "2026-11-30"})
        self.call("PUT", "/goal", {**GOAL, "day": "2026-11-29"})
        self.assertIsNone(self.call("GET", "?week=2026-11-30")["week"])
        # Nothing on the day of the race, and nothing the day before
        self.assertLess(max(s["day"] for s in self.sessions()), "2026-11-28")

    def test_the_season_is_over(self):
        self.ready()
        self.env.today = date(2027, 4, 12)
        plan = self.call("GET")
        self.assertEqual((plan["goal"], plan["season"], plan["can_make"]), (None, None, False))


class BackgroundTests(PlanTestCase):
    def make_due(self, today: date, hour: int) -> int:
        with self.env.SessionLocal() as db:
            return make_due_weeks(db, today, hour, NOW)

    def weeks(self) -> list[date]:
        with self.env.SessionLocal() as db:
            return [week.start for week in db.query(PlanWeek).order_by(PlanWeek.start)]

    def test_the_next_week_on_sunday_evening(self):
        self.ready()
        sunday = date(2026, 11, 29)
        self.assertEqual(self.make_due(sunday, 17), 0)
        self.assertEqual(self.make_due(sunday, 18), 1)
        self.assertEqual(self.make_due(sunday, 19), 0)
        self.assertEqual(self.weeks(), [date(2026, 11, 23), date(2026, 11, 30)])

    def test_a_week_that_is_missing_is_made_up_for(self):
        self.ready()
        # The server was off on Sunday
        self.assertEqual(self.make_due(date(2026, 12, 2), 7), 1)
        self.assertEqual(self.weeks()[-1], date(2026, 11, 30))
        with self.env.SessionLocal() as db:
            days = [s.day for s in db.query(PlanSession).filter(PlanSession.day >= date(2026, 11, 30))]
        self.assertGreaterEqual(min(days), date(2026, 12, 2))

    def test_nothing_after_the_goal_and_nothing_without_one(self):
        self.assertEqual(self.make_due(date(2026, 11, 29), 20), 0)
        self.ready(day="2026-11-29")
        self.assertEqual(self.make_due(date(2026, 11, 29), 20), 0)

    def test_the_job_looks_once_a_minute(self):
        self.ready()
        seconds = [0.0]
        job = PlanWeeks(self.env.SessionLocal, FixedClock(date(2026, 11, 29), 18), lambda: seconds[0])
        self.assertEqual(job.run_due(), 1)
        with self.env.SessionLocal() as db:
            db.query(PlanSession).filter(PlanSession.day >= date(2026, 11, 30)).delete()
            db.query(PlanWeek).filter(PlanWeek.start == date(2026, 11, 30)).delete()
            db.commit()
        self.assertEqual(job.run_due(), 0)
        seconds[0] = 61.0
        self.assertEqual(job.run_due(), 1)


class SessionTests(PlanTestCase):
    def test_steps_targets_and_reasons_in_both_languages(self):
        sessions = self.ready()["week"]["sessions"]
        hard = next((s for s in sessions if s["reps"]), None)
        run = next(s for s in sessions if s["modality"] == "run" and s["kind"] in ("easy", "long"))
        read = self.call("GET", f"/sessions/{run['id']}")
        self.assertEqual(
            sum(b["repeat"] * sum(s["seconds"] for s in b["steps"]) for b in read["blocks"]), run["minutes"] * 60
        )
        self.assertEqual(read["aims_from"], "own")
        self.assertTrue(read["blocks"][0]["steps"][0]["aims"][0].startswith("Puls bis"), read["blocks"])
        self.assertIn("tid_mostly_low", [rule["rule"] for rule in read["why"]])
        self.assertTrue(all(rule["evidence"] for rule in read["why"]))
        english = self.call("GET", f"/sessions/{run['id']}?lang=en")
        self.assertTrue(english["blocks"][0]["steps"][0]["aims"][0].startswith("Heart rate up to"))
        self.assertNotEqual(english["why"][0]["text"], read["why"][0]["text"])
        if hard:
            blocks = self.call("GET", f"/sessions/{hard['id']}")["blocks"]
            self.assertEqual(blocks[1]["repeat"], hard["reps"])

    def test_without_thresholds_only_the_impression(self):
        self.call("PUT", "/profile", {**PROFILE, "thresholds": {}})
        self.call("PUT", "/goal", GOAL)
        run = next(s for s in self.call("GET")["week"]["sessions"] if s["modality"] == "run")
        read = self.call("GET", f"/sessions/{run['id']}")
        self.assertIsNone(read["aims_from"])
        self.assertEqual(len(read["blocks"][0]["steps"][0]["aims"]), 1)

    def test_every_rule_has_its_english_sentence(self):
        rules = Rules.load()
        self.assertEqual(set(rule_texts.english()["rules"]), rules.rule_ids())
        self.assertEqual(set(rule_texts.english()["evidence"]), set(rules.data["evidence"]))

    def test_strength_has_no_steps_and_no_file(self):
        strength = next(s for s in self.ready()["week"]["sessions"] if s["group"] == "strength")
        read = self.call("GET", f"/sessions/{strength['id']}")
        self.assertEqual((read["blocks"], read["devices"], read["aims_from"]), ([], [], None))
        self.assertEqual(
            self.error("GET", f"/sessions/{strength['id']}/workout?device=garmin", None, 404), "no_workout_file"
        )

    def test_a_workout_file(self):
        run = next(s for s in self.ready()["week"]["sessions"] if s["modality"] == "run")
        devices = self.call("GET", f"/sessions/{run['id']}")["devices"]
        self.assertEqual([(d["key"], d["tested"]) for d in devices], [("garmin", False), ("other", False)])
        response = self.alex.get(f"/v1/plan/sessions/{run['id']}/workout?device=garmin")
        self.assertEqual(response.content[8:12], b".FIT")
        self.assertIn(f'filename="{run["day"]}-run-', response.headers["content-disposition"])
        for device in ("zwift", "coros", "nothing"):
            self.assertEqual(
                self.error("GET", f"/sessions/{run['id']}/workout?device={device}", None, 404), "no_workout_file"
            )


class CalendarTests(PlanTestCase):
    def key(self, scope: str) -> str:
        made = self.alex.post("/v1/account/tokens", json={"label": "Calendar", "scopes": [scope]})
        self.assertEqual(made.status_code, 201, made.text)
        return made.json()["token"]

    def test_the_feed_opens_with_its_own_key_in_the_address_and_nothing_else_does(self):
        sessions = self.ready()["week"]["sessions"]
        other = TestClient(app)
        key = self.key("calendar")
        feed = other.get(f"/v1/plan/calendar.ics?key={key}")
        self.assertEqual(feed.status_code, 200)
        self.assertTrue(feed.headers["content-type"].startswith("text/calendar"))
        self.assertEqual(feed.text.count("BEGIN:VEVENT"), len(sessions))
        self.assertIn("SUMMARY:Laufen", feed.text)
        self.assertIn("SUMMARY:Run", other.get(f"/v1/plan/calendar.ics?key={key}&lang=en").text)
        self.assertEqual(other.get(f"/v1/overview/today?key={key}").status_code, 401)
        bearer = {"Authorization": f"Bearer {key}"}
        self.assertEqual(
            other.get("/v1/overview/today", headers=bearer).json()["detail"]["code"], "token_missing_scope"
        )
        read = {"Authorization": f"Bearer {self.key('read')}"}
        self.assertEqual(other.get("/v1/plan/calendar.ics", headers=read).status_code, 403)
        self.assertEqual(other.get("/v1/plan/calendar.ics").status_code, 401)

    def test_a_moved_session_stays_the_same_entry_and_a_skipped_one_goes(self):
        sessions = self.ready()["week"]["sessions"]
        before = self.alex.get("/v1/plan/calendar.ics").text
        uids = {line for line in before.splitlines() if line.startswith("UID:")}
        self.call("PATCH", f"/sessions/{sessions[0]['id']}", {"day": "2026-11-27"})
        after = self.alex.get("/v1/plan/calendar.ics").text
        self.assertEqual(uids, {line for line in after.splitlines() if line.startswith("UID:")})
        self.assertIn("DTSTART;VALUE=DATE:20261127", after)
        self.call("PATCH", f"/sessions/{sessions[0]['id']}", {"state": "skipped"})
        self.assertEqual(self.alex.get("/v1/plan/calendar.ics").text.count("BEGIN:VEVENT"), len(sessions) - 1)


class ElsewhereTests(PlanTestCase):
    def test_the_overview_has_plan_and_goal(self):
        sessions = self.ready()["week"]["sessions"]
        run = next(s for s in sessions if s["group"] == "run")
        self.train(f"{run['day']}T07:00:00")
        self.call("PATCH", f"/sessions/{sessions[-1]['id']}", {"state": "skipped"})
        today = self.alex.get("/v1/overview/today").json()
        self.assertEqual(today["goal"], {"name": "Stadtlauf", "date": "2027-04-11", "days_left": 138})
        self.assertEqual(today["week"]["minutes_planned"], sum(s["minutes"] for s in sessions[:-1]))
        days = self.alex.get("/v1/overview/days").json()["days"]
        planned = {entry["id"]: entry for day in days for entry in day["planned"]}
        self.assertEqual(set(planned), {s["id"] for s in sessions[:-1]})
        self.assertEqual(
            planned[run["id"]],
            {"id": run["id"], "sport": "run", "kind": run["kind"], "minutes": run["minutes"], "done": True},
        )

    def test_my_data_and_deleting_the_account(self):
        self.ready()
        plan = self.alex.get("/v1/account/export.json").json()["plan"]
        self.assertEqual(plan["goal"]["name"], "Stadtlauf")
        self.assertEqual(plan["profile"]["days"], PROFILE["days"])
        self.assertTrue(plan["sessions"] and plan["weeks"])
        self.call("PUT", "/profile", PROFILE, client=self.sam)
        self.call("PUT", "/goal", GOAL, client=self.sam)
        self.assertEqual(self.sam.request("DELETE", "/v1/account", json={"password": PASSWORD}).status_code, 204)
        with self.env.SessionLocal() as db:
            for model in (PlanSession, PlanWeek):
                self.assertEqual({row.user_id for row in db.query(model)}, {self.alex_id})


if __name__ == "__main__":
    unittest.main()
