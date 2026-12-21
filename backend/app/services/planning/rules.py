"""The rule book: read it, check it, hand out its numbers and the reasons behind them."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from .model import Discipline, Modality, Phase, Zones

_HERE = Path(__file__).parent
_CLASSES = {"near", "general"}
_ENDURANCE = [m for m in Modality if m not in (Modality.STRENGTH, Modality.OTHER)]


@dataclass(frozen=True)
class Source:
    key: str
    cite: str
    doi: str


@dataclass(frozen=True)
class Explanation:
    """Why a rule is there: its sentence, how well it is backed, and by whom."""

    rule: str
    text: str
    evidence: str
    evidence_label: str
    sources: tuple[Source, ...]


@dataclass(frozen=True)
class Format:
    sport: str
    key: str
    label: str
    weights: dict[Discipline, float]
    taper_weeks: int
    specific_tid: str


class RulesError(ValueError):
    pass


class Rules:
    def __init__(self, data: dict[str, Any]) -> None:
        self.data = data
        self.version: str = data["version"]
        self._check()

    @classmethod
    @cache
    def load(cls, name: str = "v1") -> Rules:
        with (_HERE / f"rules_{name}.toml").open("rb") as handle:
            return cls(tomllib.load(handle))

    # ---- reasons ----

    def rule_ids(self) -> set[str]:
        return set(self.data["rules"])

    def explain(self, rule: str) -> Explanation:
        entry = self.data["rules"][rule]
        sources = tuple(Source(k, **self.data["sources"][k]) for k in entry["sources"])
        return Explanation(rule, entry["text"], entry["evidence"], self.data["evidence"][entry["evidence"]], sources)

    # ---- goals ----

    def format(self, sport: str, key: str) -> Format:
        try:
            raw = self.data["goals"][sport]["formats"][key]
        except KeyError:
            raise RulesError(f"unknown goal: {sport}/{key}") from None
        weights = {Discipline(d): w for d, w in raw["weights"].items()}
        return Format(sport, key, raw["label"], weights, raw["taper_weeks"], raw["specific_tid"])

    def sports(self) -> dict[str, list[str]]:
        return {sport: list(entry["formats"]) for sport, entry in self.data["goals"].items()}

    # ---- intensity ----

    def tid(self, phase: Phase, fmt: Format) -> Zones:
        name = self.data["tid"]["by_phase"][phase.value]
        if name == "format":
            name = fmt.specific_tid
        return Zones(**self.data["tid"]["presets"][name])

    # ---- transfer ----

    def specific(self, discipline: Discipline) -> list[Modality]:
        """The means that are the discipline itself, the main one first."""
        return [Modality(m) for m in self.data["transfer"]["specific"][discipline.value]]

    def transfer_class(self, discipline: Discipline, modality: Modality) -> str:
        """specific, near, general or none."""
        if modality in self.specific(discipline):
            return "specific"
        return self.data["transfer"]["classes"][discipline.value].get(modality.value, "none")

    def cap(self, kind: str, phase: Phase) -> float:
        return self.data["transfer"]["caps"][kind][phase.value]

    # ---- numbers by section ----

    def modality(self, modality: Modality) -> dict[str, int]:
        return self.data["modalities"][modality.value]

    def __getitem__(self, section: str) -> dict[str, Any]:
        return self.data[section]

    # ---- checks ----

    def _check(self) -> None:
        data = self.data
        problems: list[str] = []
        for rule, entry in data["rules"].items():
            if entry["evidence"] not in data["evidence"]:
                problems.append(f"rule {rule}: unknown evidence {entry['evidence']}")
            problems += [f"rule {rule}: unknown source {s}" for s in entry["sources"] if s not in data["sources"]]
        used = {s for entry in data["rules"].values() for s in entry["sources"]}
        problems += [f"source {s} backs no rule" for s in data["sources"] if s not in used]
        for section, entry in data.items():
            if isinstance(entry, dict) and "rule" in entry and entry["rule"] not in data["rules"]:
                problems.append(f"section {section}: unknown rule {entry['rule']}")
        for name, preset in data["tid"]["presets"].items():
            if abs(sum(preset.values()) - 1) > 1e-9:
                problems.append(f"tid preset {name} does not sum to 1")
        for phase in Phase:
            if data["tid"]["by_phase"][phase.value] not in {*data["tid"]["presets"], "format"}:
                problems.append(f"tid for phase {phase.value} names no preset")
            for kind in ("total", "near", "general"):
                if not 0 <= data["transfer"]["caps"][kind][phase.value] <= 1:
                    problems.append(f"cap {kind}/{phase.value} outside 0 to 1")
        for discipline in Discipline:
            specific = data["transfer"]["specific"].get(discipline.value)
            if not specific:
                problems.append(f"discipline {discipline.value} has no specific means")
            for modality, klass in data["transfer"]["classes"].get(discipline.value, {}).items():
                if klass not in _CLASSES or modality not in {m.value for m in _ENDURANCE}:
                    problems.append(f"transfer {discipline.value}/{modality}: {klass}")
        for modality in _ENDURANCE:
            if modality.value not in data["modalities"]:
                problems.append(f"no durations for {modality.value}")
        for sport, entry in data["goals"].items():
            for key, fmt in entry["formats"].items():
                where = f"goal {sport}/{key}"
                if abs(sum(fmt["weights"].values()) - 1) > 1e-9:
                    problems.append(f"{where}: weights do not sum to 1")
                if any(d not in {x.value for x in Discipline} for d in fmt["weights"]):
                    problems.append(f"{where}: unknown discipline")
                if fmt["specific_tid"] not in data["tid"]["presets"]:
                    problems.append(f"{where}: unknown tid preset")
                if str(fmt["taper_weeks"]) not in data["taper"]["factors"]:
                    problems.append(f"{where}: no taper factors for {fmt['taper_weeks']} weeks")
        for weeks, factors in data["taper"]["factors"].items():
            if len(factors) != int(weeks) or any(not 0 < f < 1 for f in factors):
                problems.append(f"taper factors for {weeks} weeks")
        for name, entry in data["targets"].items():
            if not isinstance(entry, dict):
                continue
            if entry.get("rule") not in data["rules"]:
                problems.append(f"targets {name}: unknown rule {entry.get('rule')}")
            bounds = [*entry["low"], *entry["mid"], *entry["high"]]
            if bounds != sorted(bounds) or any(entry[z][0] >= entry[z][1] for z in ("low", "mid", "high")):
                problems.append(f"targets {name}: ranges overlap or are upside down")
        if problems:
            raise RulesError("; ".join(problems))
