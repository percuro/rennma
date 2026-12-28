"""A vacation: what cannot be done there falls out or becomes something else, and nothing is said about health."""

import unittest
from datetime import timedelta

from app.models.plan import PlanSession
from app.services.planning import (
    FREE,
    Advice,
    Allowed,
    Around,
    Kind,
    Level,
    Means,
    Modality,
    Profile,
    Readiness,
    SportToday,
    Suggestion,
    Vacation,
    advise,
    suggest,
    with_vacations,
)
from tests.test_balance import BalanceTestCase
from tests.test_health_entries import TODAY, HealthTestCase, ago
from tests.test_planning_balance import DAY, IN_RANGE, KNOWN, RULES, on, session

GOOD = Readiness(5, **IN_RANGE)
PROFILE = Profile(6, 8, (0, 1, 2, 3, 4), 4, (Means(Modality.RUN), Means(Modality.SWIM), Means(Modality.BIKE)))


class RuleTests(unittest.TestCase):
    def sports(self, *possible: Modality, injured: dict | None = None) -> dict[Modality, SportToday]:
        return with_vacations(injured or {}, [Vacation(on(-2), on(2), frozenset(possible))], DAY)

    def suggest(self, planned, sports: dict, readiness: Readiness = GOOD) -> Suggestion:
        return suggest(planned, readiness, RULES, Around(sports, PROFILE, longest_run=70))

    def test_from_the_first_day_to_the_last(self) -> None:
        vacation = Vacation(on(1), on(3), frozenset({Modality.RUN}))
        away = [bool(with_vacations({}, [vacation], on(n))) for n in range(6)]
        self.assertEqual(away, [False, True, True, True, False, False])
        found = with_vacations({}, [vacation], on(2))
        self.assertNotIn(Modality.RUN, found)
        self.assertFalse(found[Modality.BIKE].possible)

    def test_an_injury_stays_beside_it(self) -> None:
        injured = {Modality.RUN: SportToday(Allowed.EASY), Modality.SWIM: SportToday(Allowed.NO)}
        found = self.sports(Modality.RUN, injured=injured)
        self.assertEqual(found[Modality.RUN], SportToday(Allowed.EASY))
        self.assertEqual(found[Modality.SWIM], SportToday(Allowed.NO, away=True))
        # The injury is what is told then
        got = self.suggest(session(modality=Modality.SWIM), found)
        self.assertEqual((got.action, got.notes, got.why), ("replace", ("sport_blocked",), ("injury_sport",)))

    def test_another_sport_or_nothing(self) -> None:
        got = self.suggest(session(minutes=60), self.sports(Modality.SWIM))
        self.assertEqual((got.action, got.notes, got.why), ("replace", ("away",), ()))
        self.assertEqual((got.replacement.modality, got.replacement.kind), (Modality.SWIM, Kind.EASY))
        self.assertNotIn("injury_sport", got.replacement.why)
        got = self.suggest(session(), self.sports())
        self.assertEqual((got.action, got.replacement, got.notes), ("rest", None, ("away",)))
        self.assertEqual(self.suggest(session(), self.sports(Modality.RUN)).action, "keep")

    def test_a_race_on_it_was_planned_with_it(self) -> None:
        got = self.suggest(session(Kind.RACE), self.sports())
        self.assertEqual((got.action, got.notes), ("keep", ()))

    def advise(self, sports: dict) -> Advice:
        return advise(DAY, GOOD, [], (Modality.RUN, Modality.SWIM), KNOWN, RULES, sports)

    def test_a_day_without_a_plan(self) -> None:
        got = self.advise(self.sports(Modality.SWIM))
        self.assertEqual((got.modality, got.sports), (Modality.SWIM, (Modality.SWIM,)))
        self.assertNotIn("injury_sport", got.why)
        got = self.advise(self.sports())
        self.assertEqual((got.level, got.notes[-1]), (Level.REST, "away_pause"))
        self.assertNotIn("injury_sport", got.why)
        got = self.advise({Modality.RUN: SportToday(Allowed.NO), Modality.SWIM: SportToday(Allowed.NO)})
        self.assertEqual(got.notes[-1], "no_sport_possible")
        self.assertTrue(FREE.possible)


class Away:
    """Entering one, for the cases below."""

    def away(self, start: str, end: str, *possible: str, status: int = 201) -> dict:
        data = {"kind": "vacation", "start": start, "end": end, "possible": list(possible)}
        return self.entries("POST", json=data, status=status)


class EntryTests(Away, HealthTestCase):
    def test_it_may_lie_ahead_and_ends_by_itself(self) -> None:
        found = self.away(ago(-3), ago(-9), "run", "run")["entries"][0]
        self.assertEqual((found["kind"], found["running"], found["days"]), ("vacation", False, 7))
        self.assertEqual((found["possible"], found["sports"], found["well_on"]), (["run"], [], None))
        states = []
        for day in (2, 3, 9, 10):
            self.to(TODAY + timedelta(days=day))
            states.append(self.entries()["entries"][0]["running"])
        self.assertEqual(states, [False, True, True, False])

    def test_what_cannot_be(self) -> None:
        for start, end, code in (
            (ago(-3), ago(-2), "vacation_ends_too_early"),
            (ago(401), ago(390), "vacation_out_of_range"),
            (ago(-390), ago(-401), "vacation_out_of_range"),
        ):
            self.assertEqual(self.away(start, end, status=422)["detail"]["code"], code)
        self.away(ago(-3), ago(-9))
        self.assertEqual(self.away(ago(-9), ago(-12), status=409)["detail"]["code"], "vacation_overlaps")
        self.away(ago(-10), ago(-12))
        self.away(ago(-20), ago(-22), "chess", status=422)

    def test_changing_and_deleting(self) -> None:
        self.away(ago(2), ago(-3))
        entry = self._newest()
        # Home already: yesterday was the last day
        data = {"kind": "vacation", "start": ago(2), "end": ago(1), "possible": ["swim"]}
        found = self.entries("PUT", f"/{entry}", data)["entries"][0]
        self.assertEqual((found["running"], found["days"], found["possible"]), (False, 2, ["swim"]))
        self.assertEqual(self.refused("PUT", f"/{entry}", {**data, "kind": "period"}, 404), "entry_not_found")
        self.assertEqual(self.entries("DELETE", f"/{entry}")["entries"], [])


class PlanTests(Away, HealthTestCase):
    """The week after this one, which begins on a Monday six days from now."""

    def ready(self, **goal) -> None:
        super().ready(**goal)
        self.call("POST", "/weeks", {"start": "2026-11-30"})

    def week(self) -> dict:
        return self.call("GET", "?week=2026-11-30")["week"]

    def sports_by_day(self) -> dict[str, set[str]]:
        out: dict[str, set[str]] = {}
        for found in self.week()["sessions"]:
            out.setdefault(found["day"], set()).add(found["modality"])
        return out

    def test_a_pause_leaves_the_whole_week_empty(self) -> None:
        self.ready()
        before = self.sports_by_day()
        self.away("2026-11-28", "2026-12-08")
        self.assertEqual((self.week()["sessions"], self.week()["notes"][-1]), ([], "vacation"))
        self.entries("DELETE", f"/{self._newest()}")
        self.assertEqual(self.sports_by_day(), before)
        self.assertNotIn("vacation", self.week()["notes"])

    def test_the_whole_week_with_what_can_be_done_there(self) -> None:
        self.ready()
        self.away("2026-11-30", "2026-12-06", "bike")
        self.assertEqual(set.union(*self.sports_by_day().values()), {"bike"})

    def test_only_its_days_are_concerned(self) -> None:
        self.ready()
        before = self.sports_by_day()
        self.away("2026-12-03", "2026-12-06")
        after = self.sports_by_day()
        self.assertEqual(after, {day: sports for day, sports in before.items() if day < "2026-12-03"})
        self.assertTrue(after)
        self.entries("DELETE", f"/{self._newest()}")
        self.away("2026-12-03", "2026-12-06", "bike")
        there = [sports for day, sports in self.sports_by_day().items() if day >= "2026-12-03"]
        self.assertTrue(there)
        self.assertEqual(set.union(*there), {"bike"})


class BalanceTests(Away, BalanceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.ready()

    def test_the_sessions_of_this_week_in_one_go(self) -> None:
        self.session()
        with self.env.SessionLocal() as db:
            planned = db.query(PlanSession).filter(PlanSession.day >= TODAY, PlanSession.day <= "2026-11-29").count()
        self.assertGreater(planned, 2)
        self.away(ago(0), ago(-9))
        morning = self.read()["morning"]
        offered = [*morning["sessions"], *morning["later"]]
        self.assertEqual(len(offered), planned)
        for advice in offered:
            self.assertEqual((advice["action"], advice["notes"], advice["why"]), ("rest", ["away"], []))
            self.assertEqual(advice["options"], ["skip", "keep"])
        # Nothing changes before the tap, and every one can be taken back
        self.assertEqual({advice["session"]["state"] for advice in offered}, {"planned"})
        morning = self.answer("POST", "/vacation")["morning"]
        offered = [*morning["sessions"], *morning["later"]]
        self.assertEqual({advice["session"]["state"] for advice in offered}, {"skipped"})
        one = offered[-1]["session"]["id"]
        self.answer("DELETE", f"/sessions/{one}")
        self.assertEqual(self.advice(self.read(), one, "later")["session"]["state"], "planned")

    def test_kept_ones_stay_kept(self) -> None:
        hard = self.session()
        self.away(ago(0), ago(0))
        self.answer("POST", f"/sessions/{hard}", {"action": "keep"})
        self.answer("POST", "/vacation")
        self.assertEqual(self.advice(self.read(), hard)["session"]["state"], "planned")

    def test_nothing_is_moved_into_it(self) -> None:
        with self.env.SessionLocal() as db:
            db.query(PlanSession).filter(PlanSession.user_id == self.alex_id, PlanSession.day != TODAY).delete()
            db.commit()
        hard = self.session()
        self.session("easy", day=TODAY + timedelta(days=2), minutes=45)
        self.assertEqual(self.advice(self.feel(2), hard)["move_to"], ago(-2))
        self.away(ago(-2), ago(-2))
        advice = self.advice(self.read(), hard)
        self.assertEqual((advice["options"], advice["move_to"]), (["easier", "keep"], None))

    def test_it_is_nothing_about_the_body(self) -> None:
        self.away(ago(1), ago(-3))
        health = self.read()["health"]
        self.assertEqual((health["sports"], health["see_doctor"], health["next_vacation"]), ([], False, None))
        self.assertEqual([entry["kind"] for entry in health["running"]], ["vacation"])
        self.assertIsNone(self.read()["ask"] and self.read()["ask"].get("entry_id"))
        self.answer("PUT", f"/entries/{self._newest()}/unchanged", status=404)

    def test_the_next_one_is_told(self) -> None:
        self.away(ago(-30), ago(-40))
        self.away(ago(-5), ago(-9), "swim")
        found = self.read()["health"]
        self.assertEqual((found["running"], found["next_vacation"]["start"]), ([], ago(-5)))
