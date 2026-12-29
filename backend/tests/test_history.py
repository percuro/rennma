"""Today, the history and single activities: sums by day, week, month and group."""

import unittest
from datetime import date, datetime, timedelta

from app.models.activity import Activity
from tests.support import UsersSetupMixin


class HistoryTests(UsersSetupMixin, unittest.TestCase):
    """Today is Tuesday, 24 November 2026."""

    def add(self, start: str, group: str = "run", seconds: int = 3600, user_id: int | None = None, **fields) -> int:
        started = datetime.fromisoformat(start)
        with self.env.SessionLocal() as db:
            number = db.query(Activity).count() + 1
            row = Activity(
                user_id=user_id or self.alex_id,
                garmin_id=number,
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

    def test_today_without_anything(self):
        today = self.alex.get("/v1/today").json()
        self.assertEqual((today["date"], today["seconds"], today["last"]), ("2026-11-24", 0, None))
        self.assertEqual([day["start"] for day in today["days"]][::6], ["2026-11-23", "2026-11-29"])
        self.assertEqual([week["load"] for week in today["weeks"]], [None] * 6)
        self.assertIsNone(today["load"])

    def test_today(self):
        self.add("2026-11-22T10:00:00", "bike", 7200, load=100.4)
        self.add("2026-11-23T07:00:00", "swim", 1800, load=20.0)
        self.add("2026-11-23T18:00:00", "strength", 1200)
        newest = self.add("2026-11-24T06:00:00", "run", 2400, load=50.6)
        self.add("2026-10-18T10:00:00", "run", 999, load=9.0)
        self.add("2026-11-24T07:00:00", "run", 5000, user_id=self.sam_id)
        today = self.alex.get("/v1/today").json()
        self.assertEqual(today["seconds"], 5400)
        monday = today["days"][0]
        self.assertEqual(monday["parts"], [{"group": "swim", "seconds": 1800}, {"group": "strength", "seconds": 1200}])
        self.assertEqual(
            [(w["start"], w["seconds"], w["load"]) for w in today["weeks"]][-2:],
            [("2026-11-16", 7200, 100), ("2026-11-23", 5400, 71)],
        )
        # Six weeks reach back to 19 October
        self.assertEqual((today["weeks"][0]["start"], today["weeks"][0]["seconds"]), ("2026-10-19", 0))
        self.assertEqual(today["last"]["id"], newest)

    def load(self, loads: dict[int, float | None]) -> dict | None:
        """The load on Today after activities so many days ago."""
        for ago, value in loads.items():
            self.add(f"{date(2026, 11, 24) - timedelta(days=ago)}T10:00:00", load=value)
        return self.alex.get("/v1/today").json()["load"]

    def test_the_load_against_the_weeks_before(self):
        # Every other day the same, the last one yesterday: the open day is not a light one
        self.assertEqual(self.load({n: 50.0 for n in range(1, 28, 2)}), {"week": 200, "usual": 175, "trend": "usual"})

    def test_more_load_than_usual(self):
        self.assertEqual(
            self.load({**{n: 40.0 for n in range(7, 28)}, **{n: 60.0 for n in range(7)}}),
            {"week": 420, "usual": 280, "trend": "more"},
        )

    def test_less_load_after_a_light_week(self):
        self.assertEqual(self.load({n: 40.0 for n in range(8, 28)}), {"week": 0, "usual": 280, "trend": "less"})

    def test_the_first_two_weeks_have_nothing_to_compare_with(self):
        self.assertEqual(self.load({n: 40.0 for n in range(20)}), {"week": 280, "usual": None, "trend": None})

    def test_training_without_a_load_is_a_gap(self):
        self.assertIsNone(self.load({n: None for n in range(28)}))

    def test_weeks(self):
        self.add("2026-11-24T06:00:00", "run", 2400, meters=8000.0)
        self.add("2026-11-02T06:00:00", "bike", 3600, meters=30000.0)
        self.add("2026-11-01T06:00:00", "bike", 3600, meters=30000.0)
        history = self.alex.get("/v1/history?span=4w").json()
        self.assertEqual((history["unit"], history["start"], history["end"]), ("week", "2026-11-02", "2026-11-29"))
        self.assertEqual([bucket["seconds"] for bucket in history["buckets"]], [3600, 0, 0, 2400])
        self.assertEqual((history["seconds"], history["meters"], history["count"]), (6000, 38000.0, 2))
        self.assertEqual([group["group"] for group in history["groups"]], ["bike", "run"])
        self.assertEqual(len(self.alex.get("/v1/history?span=12w").json()["buckets"]), 12)

    def test_months(self):
        self.add("2025-12-01T00:00:00", seconds=60)
        self.add("2025-11-30T23:59:00", seconds=60)
        self.add("2026-02-28T10:00:00", seconds=120)
        history = self.alex.get("/v1/history?span=year").json()
        self.assertEqual((history["unit"], history["count"]), ("month", 2))
        self.assertEqual((history["start"], history["end"], len(history["buckets"])), ("2025-12-01", "2026-11-30", 12))
        self.assertEqual(
            history["buckets"][2],
            {"start": "2026-02-01", "end": "2026-02-28", "seconds": 120, "parts": [{"group": "run", "seconds": 120}]},
        )

    def test_an_unknown_span(self):
        self.assertEqual(self.alex.get("/v1/history?span=ever").status_code, 422)

    def test_pages(self):
        # Two of them started at the same moment: none is lost or shown twice between two pages
        moments = ["2026-11-20T06:00:00", "2026-11-21T06:00:00", "2026-11-21T06:00:00", "2026-11-22T06:00:00"]
        numbers = [self.add(moment) for moment in moments]
        self.add("2026-11-23T06:00:00", user_id=self.sam_id)
        seen, before = [], None
        for _ in range(4):
            page = self.alex.get("/v1/activities", params={"limit": 1, **({"before": before} if before else {})}).json()
            seen += [row["id"] for row in page["activities"]]
            before = page["next_before"]
        self.assertEqual(seen, numbers[::-1])
        self.assertIsNone(before)
        self.assertEqual(self.alex.get("/v1/activities?before=nonsense").status_code, 422)

    def test_one_activity(self):
        zones = {f"zone{n}": seconds for n, seconds in enumerate((60, 120, 0, 0, 0), start=1)}
        full = self.add("2026-11-24T06:00:00", heart_rate=140, power=None, **zones)
        bare = self.add("2019-11-24T06:00:00")
        self.assertEqual(self.alex.get(f"/v1/activities/{full}").json()["zones"], [60, 120, 0, 0, 0])
        answer = self.alex.get(f"/v1/activities/{bare}").json()
        self.assertEqual((answer["zones"], answer["heart_rate"], answer["load"]), (None, None, None))

    def test_only_ones_own(self):
        number = self.add("2026-11-24T06:00:00")
        self.assertEqual(self.sam.get(f"/v1/activities/{number}").status_code, 404)
        self.assertEqual(self.sam.get("/v1/activities").json()["activities"], [])
        self.assertEqual(self.sam.get("/v1/history").json()["count"], 0)
        for path in ("today", "history", "activities", f"activities/{number}"):
            self.assertEqual(self.env.client(None).get(f"/v1/{path}").status_code, 401)

    def test_the_first_of_a_month(self):
        from app.services.history_service import month_start

        self.assertEqual(month_start(date(2026, 1, 31), -1), date(2025, 12, 1))
        self.assertEqual(month_start(date(2026, 12, 31), 1), date(2027, 1, 1))


if __name__ == "__main__":
    unittest.main()
