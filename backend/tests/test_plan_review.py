"""A week looked back on, and the two strands of the training DNA."""

import unittest
from datetime import date, datetime, timedelta

from app.models.daily import DailyValues
from app.models.plan import PlanSession, PlanWeek
from app.services.dna_service import place
from tests.test_plan import PlanTestCase

NOW = datetime(2026, 11, 24, 12)
EASY = {"zone1": 600, "zone2": 3000, "zone3": 0, "zone4": 0, "zone5": 0}
HARD = {"zone1": 300, "zone2": 900, "zone3": 1200, "zone4": 1200, "zone5": 0}


class ReviewTests(PlanTestCase):
    """Today is Tuesday, 24 November 2026; the week looked at is the one before."""

    def week(self, start: str, *sessions: tuple) -> None:
        """Sessions as (day of the week, group, kind, minutes, (low, mid, high), state)."""
        first = date.fromisoformat(start)
        with self.env.SessionLocal() as db:
            week = PlanWeek(
                user_id=self.alex_id,
                start=first,
                phase="base",
                recovery=False,
                notes=[],
                rules_version="1.2",
                created_at=NOW,
            )
            for n, (weekday, group, kind, minutes, zones, state) in enumerate(sessions):
                day = first + timedelta(days=weekday)
                week.sessions.append(
                    PlanSession(
                        user_id=self.alex_id,
                        uid=f"{start}-{n}",
                        day=day,
                        planned_day=day,
                        modality=group,
                        group=group,
                        kind=kind,
                        minutes=minutes,
                        zone_low=zones[0],
                        zone_mid=zones[1],
                        zone_high=zones[2],
                        reps=0,
                        rep_minutes=0,
                        indoor=False,
                        tags=[],
                        why=[],
                        state=state,
                        changed_at=NOW,
                    )
                )
            db.add(week)
            db.commit()

    def last_week(self) -> None:
        self.week(
            "2026-11-16",
            (0, "run", "easy", 60, (60, 0, 0), None),
            (2, "run", "threshold", 60, (40, 20, 0), None),
            (4, "strength", "strength", 30, (0, 0, 0), None),
            (5, "bike", "long", 90, (90, 0, 0), "skipped"),
        )

    def test_planned_against_done(self):
        self.last_week()
        self.train("2026-11-16T07:00:00", "run", 60, load=70, **EASY)
        self.train("2026-11-18T07:00:00", "run", 60, load=110, **HARD)
        self.train("2026-11-20T07:00:00", "swim", 30)
        found = self.call("GET", "/review?week=2026-11-18")
        self.assertEqual((found["start"], found["end"], found["today"]), ("2026-11-16", "2026-11-22", "2026-11-24"))
        self.assertEqual(
            found["planned"],
            {
                **{"sessions": 4, "hard": 1, "minutes": 240, "minutes_so_far": 240},
                "zones": {"low": 190, "mid": 20, "high": 0},
            },
        )
        self.assertEqual(
            found["done"],
            {
                **{"activities": 3, "minutes": 150, "load": 180},
                **{"sessions": 2, "hard": 1, "skipped": 1, "extra": 1},
                **{"zones": {"low": 80, "mid": 20, "high": 20}, "zones_minutes": 120},
            },
        )
        self.assertEqual(
            [(row["group"], row["planned"], row["done"]) for row in found["groups"]],
            [("swim", 0, 30), ("bike", 90, 0), ("run", 120, 120), ("strength", 30, 0)],
        )
        self.assertEqual((found["verdict"], found["notes"]), ("less", ["harder_than_planned"]))
        self.assertEqual(len(found["weeks"]), 8)
        self.assertEqual(found["weeks"][-1], {"start": "2026-11-16", "planned": 240, "done": 150})
        self.assertEqual(found["weeks"][0], {"start": "2026-09-28", "planned": None, "done": 0})
        self.assertFalse(found["earlier"])

    def test_the_verdict(self):
        self.week("2026-11-16", (0, "run", "easy", 100, (100, 0, 0), None))
        for minutes, verdict in ((84, "less"), (1, "as_planned"), (30, "as_planned"), (1, "more")):
            # Added up: 84, 85, 115, 116
            self.train("2026-11-17T07:00:00", "run", minutes)
            self.assertEqual(self.call("GET", "/review?week=2026-11-16")["verdict"], verdict)

    def test_a_hard_session_that_was_missed(self):
        self.last_week()
        self.train("2026-11-16T07:00:00", "run", 230)
        found = self.call("GET", "/review?week=2026-11-16")
        self.assertEqual((found["verdict"], found["notes"]), ("as_planned", ["hard_missed"]))
        self.assertEqual((found["done"]["zones"], found["done"]["load"]), (None, None))

    def test_the_running_week_is_not_judged(self):
        self.week(
            "2026-11-23",
            (0, "run", "easy", 40, (40, 0, 0), None),
            (1, "run", "threshold", 50, (30, 20, 0), None),
            (5, "run", "long", 90, (90, 0, 0), None),
        )
        found = self.call("GET", "/review")
        self.assertEqual((found["start"], found["verdict"], found["notes"]), ("2026-11-23", "running", []))
        self.assertEqual((found["planned"]["minutes"], found["planned"]["minutes_so_far"]), (180, 40))

    def test_without_a_plan_only_what_was_done(self):
        self.train("2026-11-10T07:00:00", "bike", 90, load=80)
        found = self.call("GET", "/review?week=2026-11-16")
        self.assertEqual((found["planned"], found["verdict"], found["earlier"]), (None, "no_plan", True))
        self.assertEqual((found["done"]["activities"], found["done"]["load"], found["done"]["sessions"]), (0, 0, None))
        self.assertEqual(found["weeks"][-2]["done"], 90)

    def test_no_week_ahead_and_nobody_elses(self):
        self.last_week()
        self.assertEqual(self.error("GET", "/review?week=2026-11-30", None, 422), "date_out_of_range")
        other = self.call("GET", "/review?week=2026-11-16", client=self.sam)
        self.assertEqual((other["planned"], other["earlier"]), (None, False))


class DnaTests(PlanTestCase):
    def nights(self, *values: int | None, until: str = "2026-11-24") -> None:
        """HRV of the nights up to `until`, the last one last."""
        end = date.fromisoformat(until)
        with self.env.SessionLocal() as db:
            for n, value in enumerate(reversed(values)):
                day = end - timedelta(days=n)
                db.add(DailyValues(user_id=self.alex_id, day=day, hrv=value, sleep_seconds=27000, sleep_score=80))
            db.commit()

    def dna(self, span: str = "4w") -> list[dict]:
        response = self.alex.get(f"/v1/recovery/dna?span={span}")
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["days"]

    def test_nothing_known_is_all_gaps(self):
        days = self.dna()
        self.assertEqual((len(days), days[-1]["day"], days[0]["day"]), (28, "2026-11-24", "2026-10-28"))
        self.assertEqual({(day["load"], day["hrv"], day["hrv_place"], day["group"]) for day in days}, {(None,) * 4})
        self.assertEqual(len(self.dna("12w")), 84)
        self.assertEqual(self.alex.get("/v1/recovery/dna?span=year").status_code, 422)

    def test_load(self):
        self.train("2026-11-20T07:00:00", "run", 60, load=70.4)
        self.train("2026-11-20T18:00:00", "bike", 90, load=50)
        self.train("2026-11-22T07:00:00", "strength", 40)
        by_day = {day["day"]: day for day in self.dna()}
        seen = [(by_day[f"2026-11-{n}"]["load"], by_day[f"2026-11-{n}"]["minutes"]) for n in range(19, 24)]
        # Before the first activity, two in a day, nothing, one without a value, nothing
        self.assertEqual(seen, [(None, 0), (120, 150), (0, 0), (None, 40), (0, 0)])
        self.assertEqual(by_day["2026-11-20"]["group"], "bike")

    def test_recovery_is_the_week_in_ones_own_range(self):
        self.nights(*[50, 60] * 10, *[50] * 7, None)
        days = self.dna()
        # Last night was not measured: a gap, although the week has a mean
        self.assertEqual((days[-1]["hrv"], days[-1]["hrv_place"], days[-1]["sleep_score"]), (None, None, 80))
        self.assertEqual(days[-2]["hrv"], 50)
        self.assertLess(days[-2]["hrv_place"], -1)
        # The first nights have no range of their own yet and take the first there is
        self.assertIsNone(days[1]["hrv_place"])
        self.assertIsNotNone(days[4]["hrv_place"])
        self.assertTrue(all(abs(day["hrv_place"] or 0) <= 3 for day in days))

    def test_too_few_nights_have_no_place(self):
        self.nights(*[55] * 13)
        self.assertEqual({day["hrv_place"] for day in self.dna()}, {None})

    def test_place(self):
        self.assertEqual([place(v, (50, 60)) for v in (55, 60, 50, 57.5, 90)], [0, 1, -1, 0.5, 3])
        self.assertEqual([place(v, (50, 50)) for v in (50, 51, 49)], [0, 3, -3])

    def test_everyone_has_their_own(self):
        self.train("2026-11-20T07:00:00", "run", 60, load=70)
        self.assertEqual({day["load"] for day in self.sam.get("/v1/recovery/dna").json()["days"]}, {None})


if __name__ == "__main__":
    unittest.main()
