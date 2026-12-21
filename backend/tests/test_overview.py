"""What other apps read: the day with its week, and several days."""

import unittest
from datetime import date, datetime, timedelta

from sqlalchemy import event

from app.models.activity import Activity
from app.models.garmin import GarminLink
from app.services.intensity import intensity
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
        for path in ("today", "days", "workouts"):
            self.assertEqual(self.env.client(None).get(f"/v1/overview/{path}").status_code, 401)

    def key(self, scope: str) -> dict[str, str]:
        response = self.alex.post("/v1/account/tokens", json={"label": "Stars", "scopes": [scope]})
        self.assertEqual(response.status_code, 201, response.text)
        return {"Authorization": f"Bearer {response.json()['token']}"}

    def test_all_workouts(self):
        self.assertEqual(self.read("workouts"), {"today": "2026-11-24", "workouts": []})
        zones = {f"zone{n}": seconds for n, seconds in enumerate((600, 1200, 300, 900, 0), start=1)}
        run = self.add("2026-11-23T17:00:00", "run", 2520, meters=7104.0, load=63.4, heart_rate=150, **zones)
        old = self.add("2014-05-01T08:00:00", "bike", 5400, heart_rate=120)
        self.add("2026-11-24T06:00:00", "strength", 1800)
        self.add("2026-11-24T06:00:00", user_id=self.sam_id)
        found = self.read("workouts")["workouts"]
        self.assertEqual(
            found[:2],
            [
                {"id": old, "date": "2014-05-01", "sport": "bike", "minutes": 90, "km": None}
                | {"intensity": None, "load": None},
                {"id": run, "date": "2026-11-23", "sport": "run", "minutes": 42, "km": 7.1}
                | {"intensity": 3, "load": 63},
            ],
        )
        self.assertEqual(len(found), 3)
        # Nothing measured goes out: neither a heart rate nor a time of day
        self.assertEqual(set(found[0]), {"id", "date", "sport", "minutes", "km", "intensity", "load"})
        self.assertEqual([w["date"] for w in self.read("workouts?since=2026-11-24")["workouts"]], ["2026-11-24"])
        self.assertEqual(self.read("workouts?since=2027-01-01")["workouts"], [])
        self.assertEqual(self.alex.get("/v1/overview/workouts?since=x").status_code, 422)
        with self.env.SessionLocal() as db:
            floors = {f"zone{n}Floor": floor for n, floor in enumerate((95, 114, 133, 152, 171), start=1)}
            db.add(
                GarminLink(user_id=self.alex_id, secret="x", hint="x", expires_on=date(2027, 1, 1), heart_zones=floors)
            )
            db.commit()
        self.assertEqual([w["intensity"] for w in self.read("workouts")["workouts"]], [1, 3, None])

    def test_who_may_read_the_workouts(self):
        run = self.add("2026-11-23T17:00:00")
        other_app = self.env.client(None)
        read = lambda headers: other_app.get("/v1/overview/workouts", headers=headers)  # noqa: E731
        self.assertEqual([w["id"] for w in read(self.key("read")).json()["workouts"]], [run])
        refused = read(self.key("calendar"))
        self.assertEqual((refused.status_code, refused.json()["detail"]["code"]), (403, "token_missing_scope"))
        unknown = read({"Authorization": "Bearer ak_not-a-key"})
        self.assertEqual((unknown.status_code, unknown.json()["detail"]["code"]), (401, "token_invalid"))
        # A key answers for its own person only
        sams = self.sam.post("/v1/account/tokens", json={"label": "Stars", "scopes": ["read"]}).json()["token"]
        self.assertEqual(read({"Authorization": f"Bearer {sams}"}).json()["workouts"], [])

    def test_thousands_in_one_query(self):
        with self.env.SessionLocal() as db:
            for number in range(2500):
                started = datetime(2026, 11, 23, 7) - timedelta(days=number)
                db.add(
                    Activity(
                        user_id=self.alex_id, garmin_id=number + 1, type_key="running", group="run",
                        started_local=started, day=started.date(), seconds=3000, meters=9000.0, heart_rate=140,
                    )
                )  # fmt: skip
            db.commit()
        asked: list[str] = []
        listen = (self.env.engine, "before_cursor_execute", lambda *args: asked.append(args[2]))
        event.listen(*listen)
        self.addCleanup(event.remove, *listen)
        found = self.read("workouts")["workouts"]
        self.assertEqual((len(found), found[-1]["date"]), (2500, "2026-11-23"))
        self.assertLess(found[0]["date"], found[1]["date"])
        self.assertEqual(sum("FROM activities" in statement for statement in asked), 1)


class IntensityTests(unittest.TestCase):
    FLOORS = {f"zone{n}Floor": floor for n, floor in enumerate((95, 114, 133, 152, 171), start=1)}

    def test_a_fifth_of_the_time_counts(self):
        for zones, expected in (
            ((3600, 0, 0, 0, 0), 0),
            ((2900, 700, 0, 0, 0), 0),
            ((600, 2600, 400, 0, 0), 1),
            ((600, 1500, 1500, 0, 0), 2),
            # Four times four minutes in an hour
            ((900, 1500, 200, 700, 300), 3),
            ((0, 100, 200, 700, 250), 4),
            ((80, 0, 0, 0, 20), 4),
        ):
            with self.subTest(zones=zones):
                self.assertEqual(intensity(zones), expected)

    def test_the_average_against_the_own_zones(self):
        for heart_rate, expected in ((80, 0), (113, 0), (114, 1), (151, 2), (152, 3), (190, 4)):
            self.assertEqual(intensity(None, heart_rate, self.FLOORS), expected)
        # Zones without a second in them say nothing
        self.assertEqual(intensity((0, 0, 0, 0, 0), 140, self.FLOORS), 2)

    def test_not_known(self):
        self.assertIsNone(intensity(None))
        self.assertIsNone(intensity(None, None, self.FLOORS))
        self.assertIsNone(intensity(None, 140))
        self.assertIsNone(intensity(None, 140, {"zone2Floor": 114}))
        self.assertIsNone(intensity(None, 140, {**self.FLOORS, "zone5Floor": 100}))


if __name__ == "__main__":
    unittest.main()
