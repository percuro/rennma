"""The rule book: it loads, it is consistent, and every source in it is written up in the dossier."""

from __future__ import annotations

import copy
import re
import tomllib
import unittest
from pathlib import Path

from app.services.planning import Discipline, Modality, Phase, Rules, RulesError

BACKEND = Path(__file__).resolve().parents[1]
RULE_BOOK = BACKEND / "app" / "services" / "planning" / "rules_v3.toml"
DOSSIER = BACKEND.parent / "docs" / "trainingsplanung-quellen.md"


def raw() -> dict:
    with RULE_BOOK.open("rb") as handle:
        return tomllib.load(handle)


class RuleBookTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rules = Rules.load()

    def test_loads_and_has_a_version(self) -> None:
        self.assertEqual(self.rules.version, "1.3")
        self.assertIs(Rules.load(), self.rules)

    def test_six_sports_can_be_a_goal(self) -> None:
        self.assertEqual(
            set(self.rules.sports()),
            {"triathlon", "running", "cycling", "xc_skiing", "trail_running", "swimming"},
        )
        for sport, formats in self.rules.sports().items():
            for key in formats:
                fmt = self.rules.format(sport, key)
                self.assertAlmostEqual(sum(fmt.weights.values()), 1.0)
                self.assertTrue(fmt.label)

    def test_unknown_goal_is_an_error(self) -> None:
        with self.assertRaises(RulesError):
            self.rules.format("running", "100k")
        with self.assertRaises(RulesError):
            self.rules.format("golf", "18")

    def test_every_rule_can_be_explained(self) -> None:
        for rule in self.rules.rule_ids():
            why = self.rules.explain(rule)
            self.assertTrue(why.text.strip(), rule)
            self.assertTrue(why.evidence_label, rule)
            for source in why.sources:
                self.assertRegex(source.doi, r"^10\.\d{4,9}/\S+$", source.key)
                self.assertRegex(source.cite, r"\b(19|20)\d\d;", source.key)

    def test_a_rule_that_claims_evidence_names_it(self) -> None:
        # Only a convention may stand without a paper (it may still cite one that says how thin the ground is)
        for rule in self.rules.rule_ids():
            why = self.rules.explain(rule)
            if why.evidence != "convention":
                self.assertTrue(why.sources, rule)

    def test_distributions_are_mostly_easy(self) -> None:
        for sport, formats in self.rules.sports().items():
            for key in formats:
                for phase in Phase:
                    tid = self.rules.tid(phase, self.rules.format(sport, key))
                    self.assertAlmostEqual(tid.total, 1.0)
                    self.assertGreaterEqual(tid.low, 0.75, (sport, key, phase))

    def test_swimming_transfers_nowhere(self) -> None:
        for modality in Modality:
            expected = "specific" if modality is Modality.SWIM else "none"
            self.assertEqual(self.rules.transfer_class(Discipline.SWIM, modality), expected)
        for discipline in Discipline:
            if discipline is not Discipline.SWIM:
                self.assertEqual(self.rules.transfer_class(discipline, Modality.SWIM), "none")

    def test_other_sports_get_less_room_towards_the_race(self) -> None:
        order = [Phase.GENERAL, Phase.BUILD, Phase.SPECIFIC, Phase.TAPER]
        for kind in ("total", "near", "general"):
            caps = [self.rules.cap(kind, phase) for phase in order]
            self.assertEqual(caps, sorted(caps, reverse=True), kind)
        for phase in order:
            self.assertLessEqual(self.rules.cap("general", phase), self.rules.cap("near", phase))
        self.assertEqual(self.rules.cap("total", Phase.TAPER), 0)

    def test_taper_cuts_volume_as_the_rule_says(self) -> None:
        # 41 to 60 % less in the last week, less of a cut the week before
        for factors in self.rules["taper"]["factors"].values():
            self.assertTrue(0.40 <= factors[-1] <= 0.59, factors)
            self.assertEqual(factors, sorted(factors, reverse=True))


class OlderRuleBookTest(unittest.TestCase):
    def test_a_plan_made_with_an_older_one_can_still_be_explained(self) -> None:
        for name, version in (("v1", "1.1"), ("v2", "1.2")):
            older = Rules.load(name)
            self.assertEqual(older.version, version)
            for rule in older.rule_ids():
                self.assertEqual(older.explain(rule).text, Rules.load().explain(rule).text, rule)


class BrokenRuleBookTest(unittest.TestCase):
    def broken(self, change) -> str:
        data = copy.deepcopy(raw())
        change(data)
        with self.assertRaises(RulesError) as caught:
            Rules(data)
        return str(caught.exception)

    def test_unknown_source(self) -> None:
        self.assertIn("unknown source", self.broken(lambda d: d["rules"]["hard_days"]["sources"].append("nobody2099")))

    def test_source_that_backs_nothing(self) -> None:
        message = self.broken(lambda d: d["sources"].update(extra2020={"cite": "X. Y. Z 2020;1:1", "doi": "10.1/x"}))
        self.assertIn("backs no rule", message)

    def test_unknown_evidence_level(self) -> None:
        self.assertIn("unknown evidence", self.broken(lambda d: d["rules"]["hard_days"].update(evidence="hearsay")))

    def test_section_pointing_at_no_rule(self) -> None:
        self.assertIn("unknown rule", self.broken(lambda d: d["taper"].update(rule="nothing")))

    def test_distribution_not_summing_to_one(self) -> None:
        self.assertIn("sum to 1", self.broken(lambda d: d["tid"]["presets"]["polarized"].update(high=0.5)))

    def test_goal_weights_not_summing_to_one(self) -> None:
        def change(data: dict) -> None:
            data["goals"]["triathlon"]["formats"]["sprint"]["weights"]["swim"] = 0.5

        self.assertIn("weights", self.broken(change))

    def test_blocks_that_do_not_fit_together(self) -> None:
        self.assertIn("race", self.broken(lambda d: d["side_races"]["running"].pop("half")).lower())
        self.assertIn("focus", self.broken(lambda d: d["focus"].pop("maintain")).lower())

    def test_a_balance_that_does_not_fit_together(self) -> None:
        self.assertIn("missing", self.broken(lambda d: d.pop("cycle")))
        self.assertIn("return_rule", self.broken(lambda d: d["illness"].update(return_rule="nothing")))
        self.assertIn("outlast", self.broken(lambda d: d["injury"].update(short_days=14)))
        self.assertIn("upside down", self.broken(lambda d: d["advice"].update(easy=[1.2, 0.8])))

    def test_target_ranges_that_overlap(self) -> None:
        self.assertIn("overlap", self.broken(lambda d: d["targets"]["power"].update(mid=[0.70, 0.95])))

    def test_targets_pointing_at_no_rule(self) -> None:
        self.assertIn("unknown rule", self.broken(lambda d: d["targets"]["pace"].update(rule="nothing")))

    def test_cap_outside_range(self) -> None:
        self.assertIn("outside 0 to 1", self.broken(lambda d: d["transfer"]["caps"]["total"].update(general=1.5)))


class DossierTest(unittest.TestCase):
    """The rule book cites, the dossier says what was read. Neither may know a paper the other does not."""

    def setUp(self) -> None:
        self.text = DOSSIER.read_text(encoding="utf-8")
        self.data = raw()

    def test_every_source_is_written_up_with_its_doi(self) -> None:
        for key, source in self.data["sources"].items():
            self.assertIn(f"`{key}`", self.text, f"{key} is missing in the dossier")
            self.assertIn(source["doi"].lower(), self.text.lower(), f"DOI of {key} is missing in the dossier")

    def test_every_rule_is_listed(self) -> None:
        for rule in self.data["rules"]:
            self.assertIn(f"`{rule}`", self.text, f"rule {rule} is missing in the dossier")

    def test_dossier_names_no_rule_that_is_gone(self) -> None:
        section = self.text.split("## Regeln und ihre Quellen", 1)[1].split("\n## ", 1)[0]
        named = set(re.findall(r"^- `([a-z0-9_]+)`", section, flags=re.MULTILINE))
        self.assertEqual(named, set(self.data["rules"]))

    def test_sources_listed_per_rule_match_the_rule_book(self) -> None:
        section = self.text.split("## Regeln und ihre Quellen", 1)[1].split("\n## ", 1)[0]
        for line in section.splitlines():
            found = re.match(r"^- `([a-z0-9_]+)`", line)
            if not found:
                continue
            keys = set(re.findall(r"`([a-z]+\d{4}[a-z]?)`", line))
            self.assertEqual(keys, set(self.data["rules"][found.group(1)]["sources"]), found.group(1))


if __name__ == "__main__":
    unittest.main()
