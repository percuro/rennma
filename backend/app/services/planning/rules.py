"""The rule book: read it, check it, hand out its numbers and the reasons behind them."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from .model import Discipline, Focus, Modality, Phase, Zones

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


@dataclass(frozen=True)
class RaceDay:
    """What a side race takes: its usual length, how hard it is, and the lighter days around it.

    before ends with the day before the race, after begins with the day after; each number is the
    share of an ordinary easy session, 0 for a free day.
    """

    minutes: int
    zones: Zones
    before: tuple[float, ...]
    after: tuple[float, ...]


class RulesError(ValueError):
    pass


class Rules:
    def __init__(self, data: dict[str, Any]) -> None:
        self.data = data
        self.version: str = data["version"]
        self._check()

    @classmethod
    @cache
    def load(cls, name: str = "v3") -> Rules:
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

    def block_format(self, sport: str) -> Format:
        """How the time of a sport is divided when no race says so."""
        try:
            return self.format(sport, self.data["blocks"]["formats"][sport])
        except KeyError:
            raise RulesError(f"unknown sport: {sport}") from None

    def side_race(self, sport: str, key: str) -> RaceDay:
        try:
            raw = self.data["side_races"][sport][key]
        except (KeyError, TypeError):
            raise RulesError(f"unknown race: {sport}/{key}") from None
        return RaceDay(raw["minutes"], Zones(**raw["zones"]), tuple(raw["before"]), tuple(raw["after"]))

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
        if "blocks" in data:
            problems += self._check_blocks()
        if "night" in data:
            problems += self._check_balance()
        if problems:
            raise RulesError("; ".join(problems))

    def _check_blocks(self) -> list[str]:
        """What version 1.2 added: blocks without a race and side races."""
        data = self.data
        problems: list[str] = []
        every = data["progression"]["recovery_every"]
        lengths = [*data["blocks"]["weeks"], data["blocks"]["renew_weeks"]]
        problems += [f"block of {n} weeks does not end with a lighter one" for n in lengths if n % every]
        for sport in data["goals"]:
            if data["blocks"]["formats"].get(sport) not in data["goals"][sport]["formats"]:
                problems.append(f"block {sport}: unknown format")
        for focus in Focus:
            entry = data["focus"].get(focus.value)
            if entry is None:
                problems.append(f"focus {focus.value} is missing")
                continue
            where = f"focus {focus.value}"
            if entry["rule"] not in data["rules"]:
                problems.append(f"{where}: unknown rule {entry['rule']}")
            if entry["phase"] not in {p.value for p in Phase}:
                problems.append(f"{where}: unknown phase")
            if entry["suggested"] not in data["blocks"]["weeks"]:
                problems.append(f"{where}: suggests a length nobody can choose")
            if entry["core_weeks"] < max(data["blocks"]["weeks"]) and not {"lead", "then"} & entry.keys():
                problems.append(f"{where}: nothing fills a longer block")
            if any(entry.get(key, Focus.BASE) not in set(Focus) for key in ("lead", "then")):
                problems.append(f"{where}: unknown focus beside it")
            stages = entry["stages"]
            if stages[0]["from_week"] != 1 or any(
                a["from_week"] >= b["from_week"] for a, b in zip(stages, stages[1:], strict=False)
            ):
                problems.append(f"{where}: stages out of order")
            for stage in stages:
                if abs(sum(stage["tid"].values()) - 1) > 1e-9:
                    problems.append(f"{where}: a distribution does not sum to 1")
                if any(n > data["hard_days"]["max_default"] for n in stage["hard"]):
                    problems.append(f"{where}: too many hard days")
        races = data["side_races"]
        for key in ("rule", "load_rule", "recovery_rule"):
            if races[key] not in data["rules"]:
                problems.append(f"side races: unknown {key}")
        for sport, entry in data["goals"].items():
            for key in entry["formats"]:
                raw = races.get(sport, {}).get(key)
                if raw is None:
                    problems.append(f"side race {sport}/{key} is missing")
                    continue
                if abs(sum(raw["zones"].values()) - 1) > 1e-9:
                    problems.append(f"side race {sport}/{key}: shares do not sum to 1")
                if not raw["before"] or not raw["after"] or any(not 0 <= f < 1 for f in raw["before"] + raw["after"]):
                    problems.append(f"side race {sport}/{key}: days around it")
        return problems

    def _check_balance(self) -> list[str]:
        """What version 1.3 added: the balance of a day, illness, injury, the cycle and advice without a plan."""
        data = self.data
        problems: list[str] = []
        for section in ("night", "exertion", "illness", "injury", "cycle", "advice", "evening", "challenges"):
            entry = data.get(section)
            if entry is None:
                problems.append(f"section {section} is missing")
                continue
            for key, value in entry.items():
                if key.endswith("_rule") and value not in data["rules"]:
                    problems.append(f"section {section}: unknown {key} {value}")
                if isinstance(value, int | float) and value <= 0:
                    problems.append(f"section {section}: {key} is not above 0")
                if isinstance(value, list) and value[0] >= value[1]:
                    problems.append(f"section {section}: {key} is upside down")
        if not problems and data["injury"]["short_days"] >= data["injury"]["return_days"]:
            problems.append("section injury: the short days outlast the way back")
        return problems
