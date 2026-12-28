"""Illness, injury and period as they are entered: sealed, one's own, and what the plan makes of them."""

import json
import unittest
from datetime import date, timedelta

from app.models.health import HealthEntry
from app.models.plan import PlanSession, PlanWeek
from tests.support import PASSWORD
from tests.test_plan import PlanTestCase

TODAY = date(2026, 11, 24)


def ago(days: int) -> str:
    return (TODAY - timedelta(days=days)).isoformat()


class HealthTestCase(PlanTestCase):
    def entries(self, method: str = "GET", path: str = "", json=None, status: int = 200, client=None):
        response = (client or self.alex).request(method, f"/v1/health-entries{path}", json=json)
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def ill(self, severity: str = "mild", start: str = ago(0), **more) -> int:
        self.entries("POST", json={"kind": "illness", "start": start, "severity": severity, **more}, status=201)
        return self._newest()

    def hurt(self, start: str = ago(0), body_part: str | None = None, well_on: str | None = None, **sports) -> int:
        limits = [{"modality": modality, "level": level} for modality, level in sports.items()]
        data = {"kind": "injury", "start": start, "body_part": body_part, "well_on": well_on, "sports": limits}
        self.entries("POST", json=data, status=201)
        return self._newest()

    def _newest(self) -> int:
        with self.env.SessionLocal() as db:
            return db.query(HealthEntry).order_by(HealthEntry.id.desc()).first().id

    def refused(self, method: str, path: str, data: dict | None, status: int) -> str:
        return self.entries(method, path, data, status)["detail"]["code"]

    def to(self, day: str | date) -> None:
        self.env.today = date.fromisoformat(day) if isinstance(day, str) else day


class EntryTests(HealthTestCase):
    def test_an_illness_from_the_first_day_to_the_last(self):
        entry = self.ill("severe", ago(2))
        found = self.entries()["entries"][0]
        self.assertEqual((found["running"], found["days"], found["severity"]), (True, 3, "severe"))
        well = {"kind": "illness", "start": ago(2), "severity": "severe", "well_on": ago(0)}
        found = self.entries("PUT", f"/{entry}", well)["entries"][0]
        self.assertEqual((found["running"], found["days"], found["well_on"]), (False, 2, ago(0)))
        self.assertEqual(self.entries("DELETE", f"/{entry}")["entries"], [])
        self.assertEqual(self.refused("DELETE", f"/{entry}", None, 404), "entry_not_found")

    def test_what_cannot_be(self):
        mild = {"kind": "illness", "severity": "mild"}
        for start, well_on, code in (
            (ago(-1), None, "entry_day_out_of_range"),
            (ago(401), None, "entry_day_out_of_range"),
            (ago(1), ago(2), "entry_ends_too_early"),
            (ago(1), ago(-1), "entry_ends_too_early"),
        ):
            data = {**mild, "start": start, "well_on": well_on}
            self.assertEqual(self.refused("POST", "", data, 422), code, data)
        self.ill()
        self.assertEqual(self.refused("POST", "", {**mild, "start": ago(3)}, 409), "already_ill")
        self.ill(start=ago(30), well_on=ago(25))
        # No diagnosis and no notes
        self.entries("POST", json={**mild, "start": ago(0), "severity": "flu"}, status=422)

    def test_an_injury_says_which_sports_go(self):
        self.assertEqual(self.entries()["sports"], ["run", "bike", "swim", "strength"])
        self.call(
            "PUT",
            "/profile",
            {"hours_now": 4, "hours_peak": 5, "days": [1, 3, 6], "long_day": 6, "means": [{"modality": "bike"}]},
        )
        self.assertEqual(self.entries()["sports"], ["bike"])
        entry = self.hurt(ago(1), "knee", run="no", bike="easy", strength="free")
        found = self.entries()["entries"][0]
        self.assertEqual(found["body_part"], "knee")
        self.assertEqual({s["modality"]: s["level"] for s in found["sports"]}, {"run": "no", "bike": "easy"})
        data = {"kind": "injury", "start": ago(1), "sports": [{"modality": "run", "level": "free"}]}
        # On the day it was entered this is a slip: nothing is left of it
        found = self.entries("PUT", f"/{entry}", data)["entries"][0]
        self.assertEqual([s["modality"] for s in found["sports"]], ["bike"])
        data["sports"] = [{"modality": "bike", "level": "free"}]
        self.assertEqual(self.refused("PUT", f"/{entry}", data, 422), "injury_without_limit")

    def test_a_sport_comes_back_in_stages(self):
        entry = self.hurt(ago(0), run="no", bike="easy")
        self.to("2026-12-08")
        data = {"kind": "injury", "start": ago(0), "sports": [{"modality": "run", "level": "free"}]}
        found = self.entries("PUT", f"/{entry}", data)["entries"][0]
        self.assertEqual({s["modality"]: s["level"] for s in found["sports"]}, {"run": "free", "bike": "easy"})
        sports = {s["modality"]: s for s in self.alex.get("/v1/balance").json()["health"]["sports"]}
        self.assertEqual((sports["run"]["returning"], sports["run"]["short"]), (True, True))
        self.assertFalse(sports["bike"]["returning"])

    def test_the_period_is_there_only_for_whoever_wants_it(self):
        begun = {"kind": "period", "start": ago(3)}
        self.assertFalse(self.entries()["cycle"])
        self.assertTrue(self.entries("PUT", "/cycle", {"on": True})["cycle"])
        self.assertEqual(self.entries("POST", json=begun, status=201)["entries"][0]["kind"], "period")
        self.assertEqual(self.refused("POST", "", {**begun, "start": ago(9)}, 409), "period_too_close")
        self.entries("POST", json={"kind": "period", "start": ago(31), "end": ago(27)}, status=201)
        self.assertEqual([e["running"] for e in self.entries()["entries"]], [False, False])
        self.assertEqual(self.entries("PUT", "/cycle", {"on": False})["entries"], [])
        self.assertEqual(len(self.entries("PUT", "/cycle", {"on": True})["entries"]), 2)

    def test_nobody_else_and_nothing_in_the_clear(self):
        entry = self.ill("severe")
        self.hurt(body_part="knee", run="no")
        self.assertEqual(self.entries(client=self.sam)["entries"], [])
        self.entries("DELETE", f"/{entry}", status=404, client=self.sam)
        with self.env.SessionLocal() as db:
            stored = " ".join(row.sealed for row in db.query(HealthEntry))
        for word in ("severe", "illness", "knee", "run"):
            self.assertNotIn(word, stored)

    def test_another_key_reads_nothing_and_breaks_nothing(self):
        self.ill()
        with self.env.SessionLocal() as db:
            db.query(HealthEntry).one().sealed = "gAAAAAnot-a-token"
            db.commit()
        found = self.entries()
        self.assertEqual((found["entries"], found["unreadable"]), ([], 1))
        self.assertEqual(self.alex.get("/v1/balance").status_code, 200)

    def test_export_and_deletion(self):
        self.alex = self.sam
        self.ill("severe", ago(1))
        self.hurt(run="no")
        exported = self.alex.get("/v1/account/export.json").json()["health_entries"]
        self.assertEqual([entry["kind"] for entry in exported], ["illness", "injury"])
        self.assertEqual(exported[0]["severity"], "severe")
        self.assertEqual(self.alex.request("DELETE", "/v1/account", json={"password": PASSWORD}).status_code, 204)
        with self.env.SessionLocal() as db:
            self.assertEqual(db.query(HealthEntry).count(), 0)


class PlanAroundTests(HealthTestCase):
    """The weeks of the plan while something is wrong."""

    def ready(self, **goal) -> dict:
        super().ready(**goal)
        return self.call("POST", "/weeks", {"start": "2026-11-30"})

    def sessions(self, start: str) -> list[dict]:
        return self.call("GET", f"?week={start}")["week"]["sessions"]

    def test_new_weeks_do_without_the_sport(self):
        self.ready()
        self.assertIn("run", {s["modality"] for s in self.sessions("2026-11-30")})
        entry = self.hurt(run="no")
        week = self.call("GET", "?week=2026-11-30")["week"]
        self.assertNotIn("run", {s["modality"] for s in week["sessions"]})
        self.assertIn("bike", {s["modality"] for s in week["sessions"]})
        self.assertIn("sport_blocked:run", week["notes"])
        # This week stays until the person taps
        self.assertIn("run", {s["modality"] for s in self.sessions("2026-11-24")})
        self.entries("DELETE", f"/{entry}")
        week = self.call("GET", "?week=2026-11-30")["week"]
        self.assertIn("run", {s["modality"] for s in week["sessions"]})
        self.assertNotIn("sport_blocked:run", week["notes"])

    def test_without_any_sport_the_week_is_empty(self):
        self.ready()
        self.hurt(run="no", bike="no", xc_skate="no", strength="no")
        self.assertEqual(self.sessions("2026-11-30"), [])

    def test_only_easily_means_no_hard_session_in_it(self):
        self.ready()
        self.hurt(run="easy")
        kinds = {s["kind"] for s in self.sessions("2026-11-30") if s["modality"] == "run"}
        self.assertTrue(kinds)
        self.assertLessEqual(kinds, {"easy", "long"})

    def test_the_reason_stands_nowhere_in_the_clear(self):
        self.ready()
        self.hurt(run="no", bike="easy")
        self.ill("severe")
        for option in self.alex.get("/v1/balance").json()["morning"]["sessions"]:
            if "skip" in option["options"]:
                self.alex.post(f"/v1/balance/sessions/{option['session']['id']}", json={"action": "skip"})
        with self.env.SessionLocal() as db:
            stored = [row.notes for row in db.query(PlanWeek)]
            stored += [[row.why, row.adaptation] for row in db.query(PlanSession)]
        text = json.dumps(stored)
        for word in ("ill", "injur", "blocked", "pain", "sick"):
            self.assertNotIn(word, text)


if __name__ == "__main__":
    unittest.main()
