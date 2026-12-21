"""What other apps read: the day with its week, and several days."""

import unittest
from datetime import date, datetime, timedelta

from app.models.activity import Activity
from tests.support import UsersSetupMixin


class OverviewTests(UsersSetupMixin, unittest.TestCase):
    """Today is Tuesday, 24 November 2026."""

    def add(self, start: str, group: str = "run", seconds: int = 3600, user_id: int | None = None, **fields) -> int:
        started = datetime.fromisoformat(start)
        with self.env.SessionLocal() as db:
            row = Activity(
                user_id=user_id or self.alex_id,
                garmin_id=db.query(Activity).count() + 1,
                type_key="running",
                group=group,
                started_local=started,
                day=started.date(),
                seconds=seconds,
                **fields,
            )
            db.add(row)
            db.commit()
            return row.id

    def read(self, path: str, status: int = 200) -> dict:
        response = self.alex.get(f"/v1/overview/{path}")
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def test_nothing_yet(self):
        today = self.read("today")
        self.assertEqual((today["planned"], today["done"], today["goal"], today["readiness"]), ([], [], None, None))
        self.assertEqual(
            today["week"],
            {"from": "2026-11-23", "to": "2026-11-29", "minutes_done": 0, "minutes_planned": None, "load": 0},
        )
        self.assertEqual(len(today["last_days"]), 28)
        self.assertEqual(today["last_days"][0], {"date": "2026-10-28", "minutes": 0, "load": 0})
        self.assertEqual(today["last_days"][-1]["date"], "2026-11-24")

    def test_a_day_with_its_week(self):
        ride = self.add("2026-11-24T17:05:00", "bike", 4510, meters=31000.0, load=88.4)
        self.add("2026-11-23T07:00:00", "swim", 2700, load=20.0)
        self.add("2026-11-22T07:00:00", "run", 6000)
        self.add("2026-11-24T06:00:00", "run", user_id=self.sam_id)
        today = self.read("today")
        self.assertEqual(
            today["done"],
            [
                {
                    "id": ride,
                    "sport": "bike",
                    "minutes": 75,
                    "meters": 31000.0,
                    "load": 88,
                    "started_at": "2026-11-24T17:05:00",
                }
            ],
        )
        self.assertEqual((today["week"]["minutes_done"], today["week"]["load"]), (120, 108))
        # Trained, but Garmin has no load for it: null, not 0
        self.assertEqual(today["last_days"][-3], {"date": "2026-11-22", "minutes": 100, "load": None})

    def test_tomorrow_at_the_latest(self):
        self.assertEqual(self.read("today?date=2026-11-25")["date"], "2026-11-25")
        for day in ("2026-11-23", "2026-11-26"):
            detail = self.read(f"today?date={day}", 422)["detail"]
            self.assertEqual((detail["code"], detail["params"]), ("date_out_of_range", {"today": "2026-11-24"}))

    def test_several_days(self):
        self.add("2026-11-01T09:00:00", "strength", 1500)
        days = self.read("days?from=2026-10-31&to=2026-11-02")
        self.assertEqual((days["today"], days["start"], days["end"]), ("2026-11-24", "2026-10-31", "2026-11-02"))
        self.assertEqual([len(day["done"]) for day in days["days"]], [0, 1, 0])
        self.assertEqual(days["days"][1]["done"][0]["sport"], "strength")
        self.assertEqual(days["days"][0], {"date": "2026-10-31", "planned": [], "done": []})

    def test_the_range(self):
        week = self.read("days")
        self.assertEqual((week["start"], week["end"], len(week["days"])), ("2026-11-23", "2026-11-29", 7))
        last = date(2026, 11, 1) + timedelta(days=61)
        self.assertEqual(len(self.read(f"days?from=2026-11-01&to={last}")["days"]), 62)
        too_long = self.read(f"days?from=2026-11-01&to={last + timedelta(days=1)}", 422)["detail"]
        self.assertEqual((too_long["code"], too_long["params"]), ("range_too_long", {"max_days": 62}))
        self.assertEqual(self.read("days?from=2026-11-02&to=2026-11-01", 422)["detail"]["code"], "invalid_range")

    def test_only_with_an_account_or_a_key(self):
        self.assertEqual(self.env.client(None).get("/v1/overview/today").status_code, 401)


if __name__ == "__main__":
    unittest.main()
