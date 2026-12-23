"""Sessions and targets in words, for the page of a session, the calendar and the workout files.

German unless told otherwise (lang="en").
"""

from __future__ import annotations

from .model import Kind, Modality, Session
from .steps import Role, Step, Workout
from .targets import Measure, Range, Target

MODALITIES = {
    Modality.RUN: "Laufen",
    Modality.TRAIL: "Trail",
    Modality.BIKE: "Rad",
    Modality.SWIM: "Schwimmen",
    Modality.XC_CLASSIC: "Langlauf klassisch",
    Modality.XC_SKATE: "Langlauf Skating",
    Modality.STRENGTH: "Kraft",
    Modality.OTHER: "Sonstiges",
}
KINDS = {Kind.EASY: "locker", Kind.LONG: "lang", Kind.THRESHOLD: "Schwelle", Kind.INTERVALS: "Intervalle"}
ROLES = {
    Role.WARMUP: "Einwärmen",
    Role.STEADY: "Locker",
    Role.WORK: "Belastung",
    Role.RECOVERY: "Pause",
    Role.COOLDOWN: "Auslaufen",
}
TAGS = {
    "brick": "Koppeleinheit: direkt nach dem Rad laufen.",
    "downhill": "Bewusst mit Bergab-Anteil.",
}
_EN_MODALITIES = {
    Modality.RUN: "Run",
    Modality.TRAIL: "Trail run",
    Modality.BIKE: "Ride",
    Modality.SWIM: "Swim",
    Modality.XC_CLASSIC: "Classic skiing",
    Modality.XC_SKATE: "Skate skiing",
    Modality.STRENGTH: "Strength",
    Modality.OTHER: "Other",
}
_EN_KINDS = {Kind.EASY: "easy", Kind.LONG: "long", Kind.THRESHOLD: "threshold", Kind.INTERVALS: "intervals"}
_EN_ROLES = {
    Role.WARMUP: "Warm-up",
    Role.STEADY: "Easy",
    Role.WORK: "Work",
    Role.RECOVERY: "Recovery",
    Role.COOLDOWN: "Cool-down",
}
_EN_TAGS = {
    "brick": "Brick: run straight after the ride.",
    "downhill": "With downhill parts on purpose.",
}


def title(session: Session, lang: str = "de") -> str:
    """For example "Rad indoor: Intervalle 5 × 4 min"."""
    names, kinds = (_EN_MODALITIES, _EN_KINDS) if lang == "en" else (MODALITIES, KINDS)
    name = names[session.modality] + (" indoor" if session.indoor else "")
    if session.kind is Kind.RACE:
        return f"{'Race' if lang == 'en' else 'Rennen'}: {session.name or name}"
    if session.kind not in kinds:
        return name
    reps = f" {session.reps} × {session.rep_minutes} min" if session.reps else ""
    return f"{name}: {kinds[session.kind]}{reps}"


def duration(seconds: int) -> str:
    """90 → "1:30 min", 600 → "10 min", 5400 → "1:30 h"."""
    minutes, rest = divmod(seconds, 60)
    if rest:
        return f"{minutes}:{rest:02d} min"
    return f"{minutes // 60}:{minutes % 60:02d} h" if minutes >= 60 else f"{minutes} min"


def target_text(target: Target, modality: Modality, lang: str = "de") -> str:
    """The main target first: "4:45–5:10 min/km, Puls 150–166, Anstrengung 5–6 von 10"."""
    return ", ".join(target_parts(target, modality, lang))


def target_parts(target: Target, modality: Modality, lang: str = "de") -> list[str]:
    en = lang == "en"
    heart_rate = "Heart rate" if en else "Puls"
    parts: dict[Measure, str] = {}
    if target.power:
        parts[Measure.POWER] = f"{_span(target.power, 5)} W"
    if target.speed:
        metres, unit = (100, "min/100 m") if modality is Modality.SWIM else (1000, "min/km")
        fast, slow = (pace(speed, metres) for speed in (target.speed.high, target.speed.low))
        parts[Measure.PACE] = f"{fast}–{slow} {unit}"
    if target.heart_rate:
        if target.zone.value == "low":
            parts[Measure.HEART_RATE] = f"{heart_rate} {'up to' if en else 'bis'} {target.heart_rate.high:.0f}"
        elif target.heart_rate_lags:
            late = "above {} towards the end" if en else "gegen Ende über {}"
            parts[Measure.HEART_RATE] = f"{heart_rate} {late.format(round(target.heart_rate.low))}"
        else:
            parts[Measure.HEART_RATE] = f"{heart_rate} {_span(target.heart_rate, 1)}"
    effort = _span(target.effort, 1)
    parts[Measure.EFFORT] = f"Effort {effort} of 10" if en else f"Anstrengung {effort} von 10"
    first = parts.pop(target.main)
    return [first, *parts.values()]


def pace(speed: float, metres: int) -> str:
    """Metres a second as minutes per kilometre or per 100 m, to five seconds or to one."""
    grid = 5 if metres == 1000 else 1
    seconds = round(metres / speed / grid) * grid
    return f"{seconds // 60}:{seconds % 60:02d}"


def step_name(step: Step, modality: Modality, lang: str = "de") -> str:
    if lang == "en":
        return _EN_ROLES[step.role]
    if step.role is Role.COOLDOWN and modality not in (Modality.RUN, Modality.TRAIL):
        return "Ausklang"
    return ROLES[step.role]


def lines(workout: Workout, lang: str = "de") -> list[str]:
    """The workout line by line, then what is special about it."""
    session = workout.session
    if session.kind is Kind.RACE:
        about = "expected time" if lang == "en" else "geschätzte Dauer"
        return [f"{duration(session.minutes * 60)}, {about}"]
    if not workout.blocks:
        free = "what you do is up to you" if lang == "en" else "Inhalt frei"
        return [f"{duration(session.minutes * 60)}, {free}"]
    out = []
    for block in workout.blocks:
        for step in block.steps:
            times = f"{block.repeat} × " if block.repeat > 1 else ""
            what = f"{times}{duration(step.seconds)} {step_name(step, session.modality, lang)}"
            out.append(f"{what}: {target_text(step.target, session.modality, lang)}")
    return out + tag_lines(session, lang)


def tag_lines(session: Session, lang: str = "de") -> list[str]:
    tags = _EN_TAGS if lang == "en" else TAGS
    return [tags[tag] for tag in session.tags if tag in tags]


def _span(values: Range, grid: int) -> str:
    low, high = (round(v / grid) * grid for v in (values.low, values.high))
    return f"{low}–{high}"
