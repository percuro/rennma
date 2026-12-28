"""The challenge of a day: three to choose from, one or none, what Garmin checks and what is ticked."""

import unittest
from datetime import timedelta

from app.services.challenges import READY, TOPICS, text_of
from tests.support import PASSWORD
from tests.test_balance import BalanceTestCase


class ChallengeTests(BalanceTestCase):
    def settings(self, method: str = "GET", path: str = "", json=None, status: int = 200) -> dict:
        response = self.alex.request(method, f"/v1/challenges{path}", json=json)
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def only(self, *keys: str) -> None:
        for ready in READY:
            self.settings("PUT", f"/ready/{ready.key}", {"on": ready.key in keys})

    def choose(self, key: str | None, status: int = 200) -> dict:
        return self.answer("PUT", "/challenge", {"key": key}, status)

    def test_three_of_different_topics_the_same_all_day(self):
        offers = self.read()["challenge"]["offers"]
        self.assertEqual([offer["topic"] for offer in offers], list(TOPICS))
        self.assertEqual(self.read()["challenge"]["offers"], offers)
        seen = set()
        for _ in range(14):
            self.env.today += timedelta(days=1)
            seen |= {offer["key"] for offer in self.read()["challenge"]["offers"]}
        self.assertGreater(len(seen), 8)

    def test_one_or_none(self):
        offers = self.read()["challenge"]["offers"]
        found = self.choose(offers[2]["key"])["challenge"]
        self.assertEqual((found["offers"], found["chosen"]["key"], found["declined"]), ([], offers[2]["key"], False))
        self.assertFalse(found["chosen"]["done"])
        self.assertTrue(self.answer("PUT", "/challenge/done", {"done": True})["challenge"]["chosen"]["done"])
        self.assertEqual(self.answer("DELETE", "/challenge")["challenge"]["offers"], offers)
        found = self.choose(None)["challenge"]
        self.assertEqual((found["declined"], found["chosen"], found["offers"]), (True, None, []))
        self.assertEqual(self.answer("PUT", "/challenge/done", {"done": True}, 404)["detail"]["code"], "no_challenge")
        self.answer("DELETE", "/challenge")
        self.assertEqual(self.choose("nonsense", 409)["detail"]["code"], "challenge_not_offered")
        self.env.today += timedelta(days=1)
        self.assertEqual(len(self.read()["challenge"]["offers"]), 3)

    def test_nothing_new_in_the_evening(self):
        offers = self.read()["challenge"]["offers"]
        self.env.hour = 18
        self.assertEqual(self.read()["challenge"]["offers"], [])
        self.env.hour = 9
        self.choose(offers[0]["key"])
        self.env.hour = 20
        self.assertEqual(self.read()["challenge"]["chosen"]["key"], offers[0]["key"])

    def test_what_garmin_checks_needs_days_to_compare_with(self):
        self.only("steps", "floors", "sleep")
        self.assertEqual(self.read()["challenge"]["offers"], [])
        for back in range(1, 9):
            self.day(back, steps=9000, floors=7, sleep_seconds=25000)
        offers = {offer["key"]: offer for offer in self.read()["challenge"]["offers"]}
        self.assertEqual(
            {key: offer["target"] for key, offer in offers.items()}, {"steps": 10000, "floors": 9, "sleep": 25200}
        )
        self.assertEqual(offers["steps"]["text"], "Geh heute 10.000 Schritte.")
        self.assertEqual(offers["sleep"]["text"], "Schlaf heute Nacht mindestens 7 Stunden.")

    def test_steps_are_open_until_they_are_reached(self):
        self.only("steps")
        for back in range(1, 9):
            self.day(back, steps=9000)
        self.day(steps=4000)
        chosen = self.choose("steps")["challenge"]["chosen"]
        self.assertEqual((chosen["value"], chosen["done"]), (4000, None))
        self.assertEqual(
            self.answer("PUT", "/challenge/done", {"done": True}, 409)["detail"]["code"], "challenge_measured"
        )
        self.day(steps=10000)
        self.assertTrue(self.read()["challenge"]["chosen"]["done"])

    def test_the_night_answers_in_the_morning(self):
        self.only("sleep")
        for back in range(1, 9):
            self.day(back, sleep_seconds=25000)
        self.day(sleep_seconds=30000)
        chosen = self.choose("sleep")["challenge"]["chosen"]
        # Last night was before it
        self.assertEqual((chosen["value"], chosen["done"]), (None, None))
        self.env.today += timedelta(days=1)
        self.assertIsNone(self.read()["challenge"]["yesterday"]["done"])
        for slept, done in ((20000, False), (25200, True)):
            self.day(sleep_seconds=slept)
            self.assertEqual(self.read()["challenge"]["yesterday"]["done"], done)
        self.env.today += timedelta(days=1)
        self.assertIsNone(self.read()["challenge"]["yesterday"])

    def test_on_a_bad_day_nothing_asks_for_movement(self):
        def topics() -> set[str]:
            return {offer["topic"] for offer in self.read()["challenge"]["offers"]}

        self.assertIn("everyday", topics())
        self.feel(2)
        self.assertEqual((topics(), len(self.read()["challenge"]["offers"])), ({"recovery", "habit"}, 3))
        self.feel(4)
        self.assertIn("everyday", topics())
        entry = self.hurt(run="easy")
        self.assertNotIn("everyday", topics())
        self.entries("DELETE", f"/{entry}")
        self.ill()
        self.assertNotIn("everyday", topics())

    def test_counted_over_the_day(self):
        self.only("drink")
        offer = self.read()["challenge"]["offers"][0]
        self.assertEqual((offer["target"], offer["value"], offer["measure"]), (3, None, None))
        found = self.choose("drink")["challenge"]["chosen"]
        self.assertEqual((found["target"], found["value"], found["done"]), (3, 0, False))
        states = []
        # More than asked for is not counted, and one too many can be taken back
        for count in (1, 3, 5, 2):
            chosen = self.answer("PUT", "/challenge/count", {"count": count})["challenge"]["chosen"]
            states.append((chosen["value"], chosen["done"]))
        self.assertEqual(states, [(1, False), (3, True), (3, True), (2, False)])
        self.assertEqual(self.answer("PUT", "/challenge/done", {"done": True})["challenge"]["chosen"]["value"], 3)
        self.assertEqual(self.answer("PUT", "/challenge/done", {"done": False})["challenge"]["chosen"]["value"], 0)
        self.answer("PUT", "/challenge/count", {"count": -1}, 422)
        # Chosen anew it begins from the start
        self.answer("PUT", "/challenge/count", {"count": 2})
        self.answer("DELETE", "/challenge")
        self.answer("PUT", "/challenge/count", {"count": 1}, 404)
        self.assertEqual(self.choose("drink")["challenge"]["chosen"]["value"], 0)

    def test_what_is_done_once_is_ticked(self):
        self.only("fruit")
        found = self.choose("fruit")["challenge"]["chosen"]
        self.assertEqual((found["target"], found["value"]), (None, None))
        self.assertTrue(self.answer("PUT", "/challenge/count", {"count": 1})["challenge"]["chosen"]["done"])

    def test_own_ones_say_how_often(self):
        self.only()
        for times in (0, 21):
            self.settings("POST", "/own", {"text": "Dehnen", "topic": "recovery", "times": times}, 422)
        own = self.settings("POST", "/own", {"text": "Dehnen", "topic": "recovery", "times": 4}, 201)["own"][0]
        self.assertEqual(own["times"], 4)
        self.assertEqual(self.choose(f"own:{own['id']}")["challenge"]["chosen"]["target"], 4)

    def test_own_ones(self):
        self.only()
        self.assertEqual(
            self.settings("POST", "/own", {"text": "   ", "topic": "habit"}, 422)["detail"]["code"], "challenge_empty"
        )
        own = self.settings("POST", "/own", {"text": " Abends  dehnen ", "topic": "recovery"}, 201)["own"][0]
        self.assertEqual((own["text"], own["times"]), ("Abends dehnen", 1))
        offer = self.read()["challenge"]["offers"][0]
        self.choose(offer["key"])
        response = self.sam.delete(f"/v1/challenges/own/{own['id']}")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.settings("DELETE", f"/own/{own['id']}")["own"], [])
        # What was chosen today stays readable
        self.assertEqual(self.read()["challenge"]["chosen"]["text"], "Abends dehnen")

    def test_switching_off(self):
        self.only("drink")
        self.assertEqual([ready["key"] for ready in self.settings()["ready"] if ready["on"]], ["drink"])
        self.assertEqual([offer["key"] for offer in self.read()["challenge"]["offers"]], ["drink"])
        self.settings("PUT", "/ready/nonsense", {"on": True}, 404)

    def test_both_languages(self):
        for ready in READY:
            target = 25200 if ready.measure else None
            german, english = text_of(ready.key, target, "de"), text_of(ready.key, target, "en")
            self.assertNotEqual(german, english)
            self.assertNotIn("{", german + english)
            self.assertNotIn("–", german)
        self.assertEqual(text_of("sleep", 27000, "de"), "Schlaf heute Nacht mindestens 7,5 Stunden.")
        self.assertEqual(text_of("steps", 12500, "en"), "Walk 12,500 steps today.")

    def test_export_and_deletion(self):
        self.choose(self.read()["challenge"]["offers"][0]["key"])
        self.assertEqual(len(self.alex.get("/v1/account/export.json").json()["challenges"]["days"]), 1)
        self.env.create_user("robin", role="admin")
        response = self.alex.request("DELETE", "/v1/account", json={"password": PASSWORD})
        self.assertEqual(response.status_code, 204, response.text)


if __name__ == "__main__":
    unittest.main()
