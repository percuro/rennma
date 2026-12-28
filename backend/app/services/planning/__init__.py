"""Training planning: a season frame or a block, the sessions of a week, and a suggestion for today.

Pure functions over plain data. The rules and their sources live in rules_v3.toml; what the sources
say is written down in docs/trainingsplanung-quellen.md.

    rules = Rules.load()
    season = build_frame(goal, profile, rules, start=date.today())   # or build_block(block, profile, rules)
    week = build_week(season.weeks[0], profile, rules, history, side_races)
    hint = suggest_today(week, date.today(), readiness, rules)     # or advise(...) without a plan
    workout = build_workout(week.sessions[0], thresholds, rules)   # stretches with targets
    file = export_workout(workout, "garmin", now, rules)           # or calendar([Entry(uid, workout, now)])
"""

from . import text
from .advice import Advice, Level, Trained, advise, days_in_row
from .blocks import FocusSuggestion, Lately, build_block, suggest_focus
from .cycle import Comparison, compare
from .evening import Bedtime, SleepTimes, bedtime, trained_late, usual_start
from .export import MAKERS, ExportError, ExportFile, Maker, export_workout
from .frame import build_frame, monday
from .ical import Entry, calendar, session_uids
from .illness import Illness, IllnessToday, Severity, illness_today
from .injury import (
    FREE,
    NO_LIMITS,
    Allowed,
    SportLimit,
    SportToday,
    instead,
    possible_sports,
    short_minutes,
    soften,
    sports_today,
)
from .model import (
    Discipline,
    Focus,
    Goal,
    History,
    Kind,
    Limit,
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
from .night import Night, judge_night
from .rules import Explanation, RaceDay, Rules, RulesError
from .steps import Block, Role, Step, Workout, build_workout
from .targets import Measure, Range, Target, Threshold, Thresholds, Zone, target, thresholds_from_garmin
from .today import Around, hrv_range, suggest, suggest_today, swap_day
from .vacation import Vacation, with_vacations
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
    "FREE",
    "NO_LIMITS",
    "Advice",
    "Allowed",
    "Around",
    "Bedtime",
    "Comparison",
    "Illness",
    "IllnessToday",
    "Level",
    "Limit",
    "Night",
    "Severity",
    "SleepTimes",
    "SportLimit",
    "SportToday",
    "Trained",
    "Vacation",
    "advise",
    "bedtime",
    "compare",
    "days_in_row",
    "illness_today",
    "instead",
    "judge_night",
    "possible_sports",
    "short_minutes",
    "soften",
    "sports_today",
    "suggest",
    "swap_day",
    "trained_late",
    "usual_start",
    "with_vacations",
]
