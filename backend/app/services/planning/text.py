"""Sessions and targets in words, for the calendar and the workout files (German, like the rest of the app)."""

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


def title(session: Session) -> str:
    """For example "Rad indoor: Intervalle 5 × 4 min"."""
    name = MODALITIES[session.modality] + (" indoor" if session.indoor else "")
    if session.kind not in KINDS:
        return name
    reps = f" {session.reps} × {session.rep_minutes} min" if session.reps else ""
    return f"{name}: {KINDS[session.kind]}{reps}"


def duration(seconds: int) -> str:
    """90 → "1:30 min", 600 → "10 min", 5400 → "1:30 h"."""
    minutes, rest = divmod(seconds, 60)
    if rest:
        return f"{minutes}:{rest:02d} min"
    return f"{minutes // 60}:{minutes % 60:02d} h" if minutes >= 60 else f"{minutes} min"


def target_text(target: Target, modality: Modality) -> str:
    """The main target first: "4:45–5:10 min/km, Puls 150–166, Anstrengung 5–6 von 10"."""
    parts: dict[Measure, str] = {}
    if target.power:
        parts[Measure.POWER] = f"{_span(target.power, 5)} W"
    if target.speed:
        metres, unit = (100, "min/100 m") if modality is Modality.SWIM else (1000, "min/km")
        fast, slow = (pace(speed, metres) for speed in (target.speed.high, target.speed.low))
        parts[Measure.PACE] = f"{fast}–{slow} {unit}"
    if target.heart_rate:
        if target.zone.value == "low":
            parts[Measure.HEART_RATE] = f"Puls bis {target.heart_rate.high:.0f}"
        elif target.heart_rate_lags:
            parts[Measure.HEART_RATE] = f"Puls gegen Ende über {target.heart_rate.low:.0f}"
        else:
            parts[Measure.HEART_RATE] = f"Puls {_span(target.heart_rate, 1)}"
    parts[Measure.EFFORT] = f"Anstrengung {_span(target.effort, 1)} von 10"
    first = parts.pop(target.main)
    return ", ".join([first, *parts.values()])


def pace(speed: float, metres: int) -> str:
    """Metres a second as minutes per kilometre or per 100 m, to five seconds or to one."""
    grid = 5 if metres == 1000 else 1
    seconds = round(metres / speed / grid) * grid
    return f"{seconds // 60}:{seconds % 60:02d}"


def step_name(step: Step, modality: Modality) -> str:
    if step.role is Role.COOLDOWN and modality not in (Modality.RUN, Modality.TRAIL):
        return "Ausklang"
    return ROLES[step.role]


def lines(workout: Workout) -> list[str]:
    """The workout line by line, then what is special about it."""
    session = workout.session
    if not workout.blocks:
        return [f"{duration(session.minutes * 60)}, Inhalt frei"]
    out = []
    for block in workout.blocks:
        for step in block.steps:
            times = f"{block.repeat} × " if block.repeat > 1 else ""
            what = f"{times}{duration(step.seconds)} {step_name(step, session.modality)}"
            out.append(f"{what}: {target_text(step.target, session.modality)}")
    return out + [TAGS[tag] for tag in session.tags if tag in TAGS]


def _span(values: Range, grid: int) -> str:
    low, high = (round(v / grid) * grid for v in (values.low, values.high))
    return f"{low}–{high}"
