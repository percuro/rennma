"""Training planning: a season frame or a block, the sessions of a week, and a suggestion for today.

Pure functions over plain data. The rules and their sources live in rules_v3.toml; what the sources
say is written down in docs/trainingsplanung-quellen.md.

    rules = Rules.load()
    season = build_frame(goal, profile, rules, start=date.today())   # or build_block(block, profile, rules)
    week = build_week(season.weeks[0], profile, rules, history, side_races)
    hint = suggest_today(week, date.today(), readiness, rules)
    workout = build_workout(week.sessions[0], thresholds, rules)   # stretches with targets
    file = export_workout(workout, "garmin", now, rules)           # or calendar([Entry(uid, workout, now)])
"""

from . import text
from .blocks import FocusSuggestion, Lately, build_block, suggest_focus
from .export import MAKERS, ExportError, ExportFile, Maker, export_workout
from .frame import build_frame, monday
from .ical import Entry, calendar, session_uids
from .model import (
    Discipline,
    Focus,
    Goal,
    History,
    Kind,
    Means,
    Modality,
    Phase,
    Profile,
    Readiness,
    SeasonFrame,
    Session,
    SideRace,
    Suggestion,
    TrainingBlock,
    WeekFrame,
    WeekPlan,
    Zones,
)
from .rules import Explanation, RaceDay, Rules, RulesError
from .steps import Block, Role, Step, Workout, build_workout
from .targets import Measure, Range, Target, Threshold, Thresholds, Zone, target, thresholds_from_garmin
from .today import hrv_range, suggest_today
from .week import build_week

__all__ = [
    "MAKERS",
    "ExportError",
    "ExportFile",
    "Maker",
    "export_workout",
    "Entry",
    "calendar",
    "session_uids",
    "Block",
    "Role",
    "Step",
    "Workout",
    "build_workout",
    "Measure",
    "Range",
    "Target",
    "Threshold",
    "Thresholds",
    "Zone",
    "target",
    "text",
    "thresholds_from_garmin",
    "Discipline",
    "Explanation",
    "Goal",
    "History",
    "Kind",
    "Means",
    "Modality",
    "Phase",
    "Profile",
    "Readiness",
    "Rules",
    "RulesError",
    "SeasonFrame",
    "Session",
    "Suggestion",
    "WeekFrame",
    "WeekPlan",
    "Zones",
    "build_frame",
    "build_week",
    "hrv_range",
    "monday",
    "suggest_today",
    "Focus",
    "FocusSuggestion",
    "Lately",
    "RaceDay",
    "SideRace",
    "TrainingBlock",
    "build_block",
    "suggest_focus",
]
