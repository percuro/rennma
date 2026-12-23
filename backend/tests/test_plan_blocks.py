"""Weeks without a race to aim at, races on the way, and what the app suggests next."""

import unittest
from datetime import date, datetime, timedelta

from app.models.plan import PlanBlock, PlanRace
from app.services.plan_service import make_due_weeks
from tests.support import PASSWORD
from tests.test_plan import GOAL, PROFILE, PlanTestCase

BLOCK = {"sport": "running", "focus": "base", "weeks": 8}
RACE = {"sport": "running", "format": "10k", "day": "2026-12-05", "name": "Nikololauf"}


class BlockTestCase(PlanTestCase):
    """Today is Tuesday, 24 November 2026."""

    def begin(self, **block) -> dict:
        self.call("PUT", "/profile", PROFILE)
        self.call("PUT", "/block", {**BLOCK, **block})
        return self.call("GET")

    def on(self, day: str, hour: int = 12) -> int:
        """Another day; what the background job makes there."""
        self.env.today = date.fromisoformat(day)
        with self.env.SessionLocal() as db:
            return make_due_weeks(db, self.env.today, hour, datetime.combine(self.env.today, datetime.min.time()))

    def weeks_of(self, hours: float, until: str, number: int = 6, **fields) -> None:
        """Weeks with one run and one ride, before the Monday `until`."""
        end = date.fromisoformat(until)
        for n in range(1, number + 1):
            for offset, group in ((1, "run"), (3, "bike")):
                day = end - timedelta(weeks=n) + timedelta(days=offset)
                self.train(f"{day}T07:00:00", group, round(hours * 30), **fields)


class BlockTests(BlockTestCase):
    def test_a_block_makes_the_running_week(self):
        plan = self.begin()
        self.assertEqual(
            plan["block"],
            {
                **{"sport": "running", "focus": "base", "weeks": 8, "renews": False},
                **{"start": "2026-11-23", "end": "2027-01-17", "reason": None, "numbers": {}},
            },
        )
        self.assertIsNone(plan["goal"])
        self.assertIsNone(plan["suggestion"])
        self.assertEqual((plan["season"]["current"], len(plan["season"]["weeks"])), (1, 8))
        self.assertEqual({week["focus"] for week in plan["season"]["weeks"]}, {"base"})
        self.assertFalse(any(week["race"] for week in plan["season"]["weeks"]))
        self.assertEqual((plan["week"]["number"], plan["week"]["focus"]), (1, "base"))
        self.assertTrue(plan["week"]["sessions"])
        session = self.call("GET", f"/sessions/{plan['week']['sessions'][0]['id']}")
        self.assertEqual(session["focus"], "base")
        # Last lighter week at the end
        self.assertTrue(plan["season"]["weeks"][-1]["recovery"])

    def test_it_can_begin_on_monday(self):
        plan = self.begin(start="next_week")
        self.assertIsNone(plan["week"])
        self.assertFalse(plan["can_make"])
        self.assertEqual((plan["block"]["start"], plan["season"]["current"]), ("2026-11-30", None))
        ahead = self.call("GET", "?week=2026-11-30")
        self.assertEqual((ahead["week"]["number"], ahead["can_make"]), (1, True))

    def test_what_can_be_chosen(self):
        self.call("PUT", "/profile", PROFILE)
        setup = self.call("GET", "/setup?lang=en")
        self.assertEqual((setup["block_weeks"], setup["renew_weeks"]), ([4, 8, 12, 16], 12))
        self.assertEqual(
            [entry["focus"] for entry in setup["focuses"]], ["base", "threshold", "vo2max", "maintain", "return"]
        )
        self.assertTrue(all(entry["why"]["text"] and entry["why"]["sources"] for entry in setup["focuses"]))
        self.assertNotEqual(setup["focuses"][0]["why"]["text"], self.call("GET", "/setup")["focuses"][0]["why"]["text"])
        self.assertEqual(setup["race_minutes"]["running"]["10k"], 60)
        for change, code in (
            ({"weeks": 5}, "block_weeks_unknown"),
            ({"sport": "chess"}, "goal_unknown"),
        ):
            self.assertEqual(self.error("PUT", "/block", {**BLOCK, **change}, 422), code)
        self.call("PUT", "/block", {**BLOCK, "focus": "luck"}, 422)

    def test_another_length_goes_on_another_focus_begins_anew(self):
        self.begin()
        self.on("2026-12-15")
        block = self.call("PUT", "/block", {**BLOCK, "weeks": 12})["block"]
        self.assertEqual((block["start"], block["end"]), ("2026-11-23", "2027-02-14"))
        block = self.call("PUT", "/block", {**BLOCK, "weeks": None})["block"]
        self.assertEqual((block["start"], block["weeks"], block["renews"]), ("2026-11-23", 12, True))
        # Shorter than it has been running already: the same again from now on
        self.on("2027-01-05")
        self.assertEqual(self.call("PUT", "/block", {**BLOCK, "weeks": 4})["block"]["start"], "2027-01-04")
        self.assertEqual(self.call("PUT", "/block", {**BLOCK, "focus": "vo2max"})["block"]["start"], "2027-01-04")
        with self.env.SessionLocal() as db:
            rows = [(row.focus, row.starts_on, row.ended_on) for row in db.query(PlanBlock).order_by("starts_on")]
        self.assertEqual(rows, [("base", date(2026, 11, 23), date(2027, 1, 4)), ("vo2max", date(2027, 1, 4), None)])

    def test_the_end_comes_with_a_suggestion(self):
        self.begin(weeks=4)
        self.weeks_of(4, "2026-12-14")
        self.on("2026-12-13", 20)
        self.assertIsNone(self.call("GET")["suggestion"])
        self.on("2026-12-15")
        found = self.call("GET")["suggestion"]
        self.assertEqual((found["focus"], found["reason"], found["start"]), ("threshold", "after_base", "2026-12-21"))
        self.assertEqual(found["sport"], "running")
        # It was not to go on by itself
        self.assertEqual(self.on("2026-12-20", 19), 0)
        self.assertEqual(self.on("2026-12-22"), 0)
        plan = self.call("GET")
        self.assertEqual((plan["block"], plan["season"], plan["week"]), (None, None, None))
        self.assertEqual(plan["suggestion"]["start"], "2026-12-21")
        # The next one from Monday on leaves the running week as it is
        self.env.today = date(2026, 12, 15)
        before = self.call("GET")["week"]["sessions"]
        self.call("PUT", "/block", {**BLOCK, "focus": "threshold", "start": "next_week"})
        plan = self.call("GET")
        self.assertEqual([s["day"] for s in plan["week"]["sessions"]], [s["day"] for s in before])
        self.assertEqual((plan["block"]["focus"], plan["suggestion"]), ("base", None))
        self.assertEqual((plan["next_block"]["focus"], plan["next_block"]["start"]), ("threshold", "2026-12-21"))
        self.assertEqual(self.call("GET", "?week=2026-12-21")["week"]["focus"], "threshold")

    def test_removing_it_takes_what_lies_ahead(self):
        self.begin()
        self.call("DELETE", "/block", status=204)
        plan = self.call("GET")
        self.assertEqual((plan["block"], plan["season"], plan["week"], plan["can_make"]), (None, None, None, False))
        self.assertEqual(self.error("POST", "/weeks", {"start": "2026-11-23"}, 409), "plan_not_ready")

    def test_everyone_has_their_own(self):
        self.begin()
        self.assertIsNone(self.call("GET", client=self.sam)["block"])
        self.call("DELETE", "/block", status=204, client=self.sam)
        self.assertIsNotNone(self.call("GET")["block"])


class RenewalTests(BlockTestCase):
    def test_until_further_notice_the_next_follows(self):
        self.begin(weeks=None)
        self.weeks_of(4, "2027-02-15")
        self.on("2027-02-13")
        plan = self.call("GET")
        self.assertEqual((plan["season"]["current"], plan["suggestion"]), (12, None))
        self.assertEqual(self.on("2027-02-14", 17), 0)
        self.assertEqual(self.on("2027-02-14", 18), 1)
        self.assertEqual(self.on("2027-02-14", 19), 0)
        ahead = self.call("GET", "?week=2027-02-15")
        self.assertEqual((ahead["week"]["number"], ahead["season"]["weeks"][0]["start"]), (1, "2027-02-15"))
        self.on("2027-02-16")
        block = self.call("GET")["block"]
        self.assertEqual((block["focus"], block["reason"], block["renews"]), ("threshold", "after_base", True))
        self.assertEqual((block["start"], block["weeks"]), ("2027-02-15", 12))
        # It starts from what was really done, not from what the first plan had arrived at
        with self.env.SessionLocal() as db:
            self.assertEqual(db.query(PlanBlock).order_by(PlanBlock.starts_on.desc()).first().hours, 4)

    def test_the_next_week_can_be_asked_for_before(self):
        self.begin(weeks=None)
        self.on("2027-02-10")
        self.assertTrue(self.call("GET", "?week=2027-02-15")["can_make"])
        plan = self.call("POST", "/weeks", {"start": "2027-02-15"})
        self.assertEqual((plan["week"]["number"], plan["block"]["start"]), (1, "2026-11-23"))

    def test_after_a_long_pause_of_the_server_it_begins_with_the_running_week(self):
        self.begin(weeks=None)
        self.assertEqual(self.on("2027-04-07"), 1)
        self.assertEqual(self.call("GET")["block"]["start"], "2027-04-05")

    def test_holding_form_stays_holding_form(self):
        self.begin(weeks=None, focus="maintain")
        self.on("2027-02-16")
        block = self.call("GET")["block"]
        self.assertEqual((block["focus"], block["reason"], block["start"]), ("maintain", None, "2027-02-15"))

    def test_a_break_is_followed_by_the_way_back(self):
        self.begin(weeks=None)
        self.weeks_of(4, "2027-01-11")
        self.on("2027-02-16")
        block = self.call("GET")["block"]
        self.assertEqual((block["focus"], block["reason"]), ("return", "after_break"))
        self.assertEqual(block["numbers"], {"percent": 0})

    def test_a_main_race_ends_it(self):
        self.begin(weeks=None)
        self.call("PUT", "/goal", GOAL)
        plan = self.call("GET")
        self.assertEqual((plan["block"], plan["goal"]["name"], len(plan["season"]["weeks"])), (None, "Stadtlauf", 20))
        self.assertIsNone(plan["week"]["focus"])
        self.on("2027-04-13")
        plan = self.call("GET")
        self.assertEqual((plan["block"], plan["season"], plan["week"]), (None, None, None))
        self.assertEqual((plan["suggestion"]["focus"], plan["suggestion"]["reason"]), ("return", "after_race"))

    def test_a_main_race_that_is_given_up_stays_on_the_way(self):
        self.ready()
        setup = self.call("PUT", "/block", BLOCK)
        self.assertIsNone(setup["goal"])
        races = [(race["name"], race["day"], race["expected"]) for race in setup["races"]]
        self.assertEqual(races, [("Stadtlauf", GOAL["day"], 125)])
        # And back
        setup = self.call("PUT", "/goal", GOAL)
        self.assertEqual((setup["block"], setup["races"]), (None, []))


class SuggestionTests(BlockTestCase):
    def suggestion(self) -> dict:
        return self.call("GET", "/setup")["suggestion"]

    def test_from_what_was_trained(self):
        self.call("PUT", "/profile", PROFILE)
        self.assertEqual((self.suggestion()["reason"], self.suggestion()["sport"]), ("nothing_known", "running"))
        easy = {"zone1": 3000, "zone2": 4000, "zone3": 200, "zone4": 0, "zone5": 0}
        self.weeks_of(4, "2026-11-23", **easy)
        found = self.suggestion()
        self.assertEqual(
            (found["focus"], found["reason"], found["numbers"]), ("vo2max", "almost_all_easy", {"percent": 3})
        )
        self.assertEqual(self.call("GET", "/setup")["hours_lately"], 4)
        self.assertEqual(self.call("GET")["suggestion"], found)

    def test_without_heart_rates_for_most_of_the_time_nobody_knows_how_hard_it_was(self):
        self.call("PUT", "/profile", PROFILE)
        self.weeks_of(4, "2026-11-23")
        self.assertEqual(self.suggestion()["reason"], "no_heart_rate")

    def test_all_three_sports_are_a_triathlon(self):
        self.call("PUT", "/profile", PROFILE)
        self.weeks_of(3, "2026-11-23")
        self.assertEqual(self.suggestion()["sport"], "running")
        self.train("2026-11-18T07:00:00", "swim", 45)
        self.assertEqual(self.suggestion()["sport"], "running")
        swims = {**PROFILE, "means": [{"modality": "swim"}, *PROFILE["means"]]}
        self.call("PUT", "/profile", swims)
        self.assertEqual(self.suggestion()["sport"], "triathlon")

    def test_the_sport_is_one_the_person_wants_to_train_with(self):
        self.weeks_of(3, "2026-11-23")
        self.assertEqual(self.suggestion()["sport"], "running")
        self.call("PUT", "/profile", {**PROFILE, "means": [{"modality": "bike"}, {"modality": "swim"}]})
        self.assertEqual(self.suggestion()["sport"], "cycling")


class RaceTests(BlockTestCase):
    def race(self, **change) -> dict:
        return self.call("POST", "/races", {**RACE, **change}, 201)["races"]

    def test_a_race_takes_its_place_in_the_week(self):
        self.begin()
        self.on("2026-11-30")
        before = self.call("GET")["week"]
        race = self.race()[0]
        self.assertEqual((race["expected"], race["days_left"], race["minutes"]), (60, 5, None))
        plan = self.call("GET")
        session = next(s for s in plan["week"]["sessions"] if s["kind"] == "race")
        self.assertEqual((session["day"], session["name"], session["minutes"]), ("2026-12-05", "Nikololauf", 60))
        self.assertEqual((session["group"], session["modality"]), ("run", "run"))
        self.assertTrue(next(w for w in plan["season"]["weeks"] if w["start"] == "2026-11-30")["side_race"])
        self.assertIn("side_race_before", " ".join(plan["week"]["notes"]))
        hard = [s for s in plan["week"]["sessions"] if s["kind"] in ("threshold", "intervals")]
        self.assertLess(len(hard), 1 + sum(s["kind"] in ("threshold", "intervals") for s in before["sessions"]))
        self.assertFalse(plan["week"]["hard_in_a_row"])
        read = self.call("GET", f"/sessions/{session['id']}")
        self.assertEqual((read["name"], read["blocks"], read["devices"]), ("Nikololauf", [], []))
        self.assertIn("side_race_load", [rule["rule"] for rule in read["why"]])
        self.assertIn("SUMMARY:Rennen: Nikololauf", self.alex.get("/v1/plan/calendar.ics").text)
        self.assertEqual(
            self.error("PATCH", f"/sessions/{session['id']}", {"day": "2026-12-04"}, 409), "race_day_fixed"
        )
        # Done like any other session
        self.train("2026-12-05T10:00:00", "run", 52)
        done = next(s for s in self.call("GET")["week"]["sessions"] if s["kind"] == "race")
        self.assertEqual(done["state"], "done")
        overview = self.alex.get("/v1/overview/days").json()["days"][5]
        self.assertEqual([(s["kind"], s["done"]) for s in overview["planned"] if s["kind"] == "race"], [("race", True)])

    def test_change_and_remove(self):
        self.begin()
        self.on("2026-11-30")
        race = self.race()[0]
        changed = self.call("PUT", f"/races/{race['id']}", {**RACE, "day": "2026-12-06", "minutes": 48, "name": ""})
        self.assertEqual(
            [(r["day"], r["expected"], r["name"]) for r in changed["races"]], [("2026-12-06", 48, "10 km")]
        )
        sessions = self.call("GET")["week"]["sessions"]
        self.assertEqual([(s["day"], s["minutes"]) for s in sessions if s["kind"] == "race"], [("2026-12-06", 48)])
        self.call("DELETE", f"/races/{race['id']}", status=204)
        plan = self.call("GET")
        self.assertEqual((plan["races"], [s for s in plan["week"]["sessions"] if s["kind"] == "race"]), ([], []))
        self.call("DELETE", f"/races/{race['id']}", status=404)

    def test_beside_a_main_race_and_in_another_sport(self):
        self.ready()
        self.on("2026-11-30")
        self.race(sport="triathlon", format="sprint", name="Hallentriathlon")
        plan = self.call("GET")
        self.assertEqual(plan["goal"]["name"], "Stadtlauf")
        session = next(s for s in plan["week"]["sessions"] if s["kind"] == "race")
        self.assertEqual((session["group"], session["modality"]), ("other", "other"))

    def test_without_a_plan_it_is_only_noted(self):
        self.race()
        plan = self.call("GET", "?week=2026-12-05")
        self.assertEqual((len(plan["races"]), plan["week"]), (1, None))

    def test_what_is_refused(self):
        self.ready()
        race = self.race()[0]
        for change, status, code in (
            ({"format": "olympic"}, 422, "goal_unknown"),
            ({"day": "2026-11-23"}, 422, "race_day_out_of_range"),
            ({"day": "2029-01-01"}, 422, "race_day_out_of_range"),
            ({}, 409, "race_day_taken"),
            ({"day": GOAL["day"]}, 409, "race_day_taken"),
        ):
            self.assertEqual(self.error("POST", "/races", {**RACE, **change}, status), code)
        self.call("POST", "/races", {**RACE, "day": "2026-12-12", "minutes": 2}, 422)
        self.call("PUT", f"/races/{race['id']}", RACE, 404, client=self.sam)
        self.call("DELETE", f"/races/{race['id']}", status=404, client=self.sam)

    def test_not_more_than_fit_a_list(self):
        for n in range(40):
            self.race(day=(date(2026, 12, 1) + timedelta(days=n)).isoformat())
        self.assertEqual(self.error("POST", "/races", {**RACE, "day": "2027-03-01"}, 409), "too_many_races")


class DataTests(BlockTestCase):
    def test_my_data_and_deleting_the_account(self):
        self.begin()
        self.call("POST", "/races", RACE, 201)
        plan = self.alex.get("/v1/account/export.json").json()["plan"]
        self.assertEqual((plan["blocks"][0]["focus"], plan["races"][0]["name"]), ("base", "Nikololauf"))
        self.call("PUT", "/block", BLOCK, client=self.sam)
        self.call("POST", "/races", RACE, 201, client=self.sam)
        self.assertEqual(self.sam.request("DELETE", "/v1/account", json={"password": PASSWORD}).status_code, 204)
        with self.env.SessionLocal() as db:
            for model in (PlanBlock, PlanRace):
                self.assertEqual({row.user_id for row in db.query(model)}, {self.alex_id})


if __name__ == "__main__":
    unittest.main()
