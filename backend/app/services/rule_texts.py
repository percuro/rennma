"""The reasons behind a session in the person's language: German from the rule book itself, English
from the translation beside it (planning/rules_v1.en.toml, complete as tests/test_plan.py checks)."""

import tomllib
from functools import cache
from pathlib import Path

from app.services import planning
from app.services.planning import Rules

_TRANSLATION = Path(planning.__file__).parent / "rules_v1.en.toml"


@cache
def english() -> dict:
    with _TRANSLATION.open("rb") as handle:
        return tomllib.load(handle)


def explain(rules: Rules, rule: str, lang: str) -> dict:
    entry = rules.explain(rule)
    text, evidence = entry.text, entry.evidence_label
    if lang == "en":
        text = english()["rules"].get(rule, text)
        evidence = english()["evidence"].get(entry.evidence, evidence)
    return {
        "rule": rule,
        "text": text,
        "evidence": evidence,
        "sources": [{"cite": source.cite, "doi": source.doi} for source in entry.sources],
    }
