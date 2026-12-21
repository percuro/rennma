"""The feed for the watch, and the stand-in server the simulator talks to."""

from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request
from dataclasses import replace
from datetime import date, timedelta
from http.server import ThreadingHTTPServer

from app.services.planning import Goal, Kind, Modality, Rules, Session, Thresholds, Zones, build_workout
from app.services.planning.watch import DAYS_AHEAD, short_title, watch_feed
from scripts.watch_dev_server import FIT_TYPE, KEY, Example, handler
from tests.planning_examples import EXAMPLES

TODAY = date(2026, 12, 21)
GOAL = Goal("triathlon", "olympic", date(2027, 7, 11), "Triathlon")


def ride(day: date, minutes: int = 60) -> Session:
    return Session(day, Modality.BIKE, Kind.THRESHOLD, minutes, Zones(low=30, mid=30), reps=3, rep_minutes=10)


class FeedTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rules = Rules.load()

    def feed(self, *sessions: Session, **more) -> dict:
        items = [(f"s{n}", build_workout(s, Thresholds(), self.rules)) for n, s in enumerate(sessions)]
        return watch_feed(items, TODAY, more.pop("goal", GOAL), 300, **more)

    def test_a_session(self) -> None:
        (row,) = self.feed(ride(TODAY))["s"]
        self.assertEqual({k: row[k] for k in "idwtmf"}, {
            "i": "s0", "d": "2026-12-21", "w": "Mo 21.", "t": "Rad 3 × 10 min", "m": 60, "f": True,
        })  # fmt: skip

    def test_only_the_days_ahead_in_order(self) -> None:
        days = [TODAY + timedelta(days=n) for n in (3, -1, 0, DAYS_AHEAD, DAYS_AHEAD - 1)]
        self.assertEqual([r["i"] for r in self.feed(*map(ride, days))["s"]], ["s2", "s0", "s4"])

    def test_strength_has_no_file(self) -> None:
        (row,) = self.feed(Session(TODAY, Modality.STRENGTH, Kind.STRENGTH, 40, Zones()))["s"]
        self.assertEqual((row["t"], row["f"]), ("Kraft", False))

    def test_marks_change_with_the_content_only(self) -> None:
        one, same, other = self.feed(ride(TODAY)), self.feed(ride(TODAY)), self.feed(ride(TODAY, 65))
        self.assertEqual(one, same)
        self.assertNotEqual((one["h"], one["s"][0]["c"]), (other["h"], other["s"][0]["c"]))
        # Monkey C numbers have 32 bits with a sign
        self.assertTrue(all(0 <= n < 2**31 for n in (one["h"], one["s"][0]["c"])))

    def test_goal_and_week(self) -> None:
        week = self.feed(week_done_min=100)["week"]
        self.assertEqual((week["p"], week["a"], week["m"]), (300, 100, "2026-12-21"))
        self.assertIsNone(self.feed()["week"]["a"])
        self.assertIsNone(self.feed(goal=replace(GOAL, day=TODAY - timedelta(days=1)))["goal"])

    def test_the_days_of_the_week(self) -> None:
        thursday = TODAY + timedelta(days=3)
        days = [TODAY - timedelta(days=1), TODAY, thursday, TODAY + timedelta(days=7)]
        items = [(f"s{n}", build_workout(ride(d), Thresholds(), self.rules)) for n, d in enumerate(days)]
        feed = watch_feed(items, thursday, None, 0, done_days=[TODAY, TODAY + timedelta(days=1)])
        self.assertEqual((feed["week"]["m"], feed["week"]["d"]), ("2026-12-21", "xx-p---"))

    def test_ids_must_fit_an_address(self) -> None:
        with self.assertRaises(ValueError):
            watch_feed([("a/b", build_workout(ride(TODAY), Thresholds(), self.rules))], TODAY, None, 0)

    def test_every_week_is_small_and_every_title_short(self) -> None:
        for name, season in EXAMPLES.items():
            example = Example(name, season.start)
            for offset in range(0, 210, 14):
                example.today = season.start + timedelta(days=offset)
                self.assertLess(len(json.dumps(example.feed(), ensure_ascii=False).encode()), 2500)
            for workout in example.workouts.values():
                self.assertLessEqual(len(short_title(workout.session)), 24)


class DevServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), handler(Example("triathlon_winter", TODAY)))
        cls.server.RequestHandlerClass.log_message = lambda *_: None
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def get(self, path: str, key: str = KEY):
        address = f"http://127.0.0.1:{self.server.server_port}{path}"
        return urllib.request.urlopen(urllib.request.Request(address, headers={"Authorization": f"Bearer {key}"}))

    def test_every_file_in_the_feed_can_be_fetched(self) -> None:
        with self.get("/api/watch/feed") as answer:
            feed = json.load(answer)
        self.assertGreater(len(feed["s"]), 5)
        for row in feed["s"]:
            if row["f"]:
                with self.get(f"/api/watch/workout/{row['i']}.fit") as answer:
                    self.assertEqual(answer.headers["Content-Type"], FIT_TYPE)
                    self.assertEqual(answer.read()[8:12], b".FIT")

    def test_no_key_no_plan(self) -> None:
        for path, key, status in (("/api/watch/feed", "wrong", 401), ("/api/watch/workout/x.fit", KEY, 404)):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                self.get(path, key)
            self.assertEqual(caught.exception.code, status)
            caught.exception.close()


if __name__ == "__main__":
    unittest.main()
