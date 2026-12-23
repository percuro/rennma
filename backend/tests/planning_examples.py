"""Seven example seasons, at least one for each sport a goal can have, and blocks without a race.

The tests compare against them and scripts/plan_preview.py prints them.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date

from app.services.planning import (
    Focus,
    Goal,
    History,
    Kind,
    Means,
    Modality,
    Profile,
    Rules,
    SeasonFrame,
    SideRace,
    TrainingBlock,
    WeekPlan,
    build_block,
    build_frame,
    build_week,
)

WINTER = frozenset({12, 1, 2, 3})
SUMMER = frozenset({4, 5, 6, 7, 8, 9, 10})
ALL_DAYS = (0, 1, 2, 3, 4, 5, 6)


@dataclass(frozen=True)
class Example:
    title: str
    goal: Goal | None
    profile: Profile
    start: date
    history: History
    block: TrainingBlock | None = None
    races: tuple[SideRace, ...] = ()

    def season(self, rules: Rules) -> SeasonFrame:
        if self.block:
            return build_block(self.block, self.profile, rules)
        return build_frame(self.goal, self.profile, rules, self.start)


def walk_with_history(example: Example, rules: Rules) -> list[tuple[History, WeekPlan]]:
    """Every week of the season in turn, as if each were done exactly as planned, with the history it was planned from.

    The longest run and the hours of the weeks before come from the plans already made; in the
    first four weeks the longest run from before the start still counts.
    """
    season = example.season(rules)
    history = example.history
    out: list[tuple[History, WeekPlan]] = []
    for frame in season.weeks:
        out.append((history, build_week(frame, example.profile, rules, history, example.races)))
        last = [plan for _, plan in out[-4:]]
        runs = [s.minutes for p in last for s in p.sessions if s.modality in (Modality.RUN, Modality.TRAIL)]
        if len(out) < 4 and example.history.longest_run_min_30d:
            runs.append(example.history.longest_run_min_30d)
        hours = tuple(sum(s.minutes for s in p.sessions if s.kind is not Kind.STRENGTH) / 60 for p in last[-3:])
        history = History(longest_run_min_30d=max(runs, default=None), recent_week_hours=hours)
    return out


def walk(example: Example, rules: Rules) -> list[WeekPlan]:
    return [plan for _, plan in walk_with_history(example, rules)]


EXAMPLES: dict[str, Example] = {
    # The case the planning was asked for: a triathlon in summer, cross-country skiing in winter
    "triathlon_winter": Example(
        title="Triathlon olympisch am 11.07.2027, im Winter mit Langlaufen",
        goal=Goal("triathlon", "olympic", date(2027, 7, 11), "Triathlon"),
        profile=Profile(
            hours_now=5.0,
            hours_peak=9.0,
            days=(0, 1, 2, 3, 5, 6),
            long_day=5,
            means=(
                Means(Modality.SWIM),
                Means(Modality.BIKE),
                Means(Modality.RUN),
                Means(Modality.XC_SKATE, months=WINTER),
                Means(Modality.XC_CLASSIC, months=WINTER, max_sessions=1),
                Means(Modality.STRENGTH),
            ),
        ),
        start=date(2026, 12, 21),
        history=History(longest_run_min_30d=50, recent_week_hours=(4.5, 5.2, 5.0)),
    ),
    "half_marathon": Example(
        title="Halbmarathon am 11.04.2027, nur Laufen und Kraft",
        goal=Goal("running", "half", date(2027, 4, 11), "Wachau-Halbmarathon"),
        profile=Profile(
            hours_now=3.5,
            hours_peak=6.0,
            days=(1, 3, 5, 6),
            long_day=6,
            means=(Means(Modality.RUN), Means(Modality.STRENGTH)),
        ),
        start=date(2026, 12, 21),
        history=History(longest_run_min_30d=70, recent_week_hours=(3.0, 3.5, 3.4)),
    ),
    "marathon_with_bike": Example(
        title="Marathon am 26.09.2027, mit Rad als zweitem Mittel",
        goal=Goal("running", "marathon", date(2027, 9, 26), "Marathon"),
        profile=Profile(
            hours_now=5.0,
            hours_peak=8.0,
            days=ALL_DAYS,
            long_day=6,
            means=(Means(Modality.RUN), Means(Modality.BIKE, max_sessions=2)),
        ),
        start=date(2027, 3, 1),
        history=History(longest_run_min_30d=90, recent_week_hours=(5.0, 4.8, 5.1)),
    ),
    "gran_fondo": Example(
        title="Radmarathon am 29.08.2027, im Winter Langlaufen statt Rad",
        goal=Goal("cycling", "road", date(2027, 8, 29), "Radmarathon"),
        profile=Profile(
            hours_now=5.0,
            hours_peak=10.0,
            days=(1, 2, 3, 5, 6),
            long_day=5,
            means=(Means(Modality.BIKE, months=SUMMER), Means(Modality.XC_SKATE, months=WINTER), Means(Modality.RUN)),
        ),
        start=date(2027, 1, 4),
        history=History(recent_week_hours=(5.0, 5.0)),
    ),
    "ski_marathon": Example(
        title="Skimarathon am 13.02.2028, im Sommer Laufen und Rad",
        goal=Goal("xc_skiing", "marathon", date(2028, 2, 13), "Skimarathon"),
        profile=Profile(
            hours_now=5.0,
            hours_peak=9.0,
            days=(0, 2, 3, 5, 6),
            long_day=6,
            means=(
                Means(Modality.XC_CLASSIC, months=frozenset({11, 12, 1, 2, 3})),
                Means(Modality.XC_SKATE, months=frozenset({11, 12, 1, 2, 3})),
                Means(Modality.RUN),
                Means(Modality.BIKE, months=SUMMER),
                Means(Modality.STRENGTH),
            ),
        ),
        start=date(2027, 6, 7),
        history=History(longest_run_min_30d=60, recent_week_hours=(5.0, 4.0, 5.0)),
    ),
    "trail_with_bike": Example(
        title="Trail 30 km am 19.06.2027, mit Laufen und etwas Rad",
        goal=Goal("trail_running", "short", date(2027, 6, 19), "Trail"),
        profile=Profile(
            hours_now=4.0,
            hours_peak=7.0,
            days=(0, 2, 4, 5, 6),
            long_day=5,
            means=(
                Means(Modality.TRAIL),
                Means(Modality.RUN),
                Means(Modality.BIKE, max_sessions=1),
                Means(Modality.STRENGTH),
            ),
        ),
        start=date(2027, 1, 11),
        history=History(longest_run_min_30d=80, recent_week_hours=(4.0, 4.2)),
    ),
    "open_water": Example(
        title="Freiwasserschwimmen am 07.08.2027",
        goal=Goal("swimming", "open_water", date(2027, 8, 7), "Seequerung"),
        profile=Profile(
            hours_now=2.5,
            hours_peak=4.0,
            days=(0, 2, 4, 5),
            long_day=5,
            means=(Means(Modality.SWIM), Means(Modality.RUN), Means(Modality.STRENGTH)),
        ),
        start=date(2027, 4, 5),
        history=History(recent_week_hours=(2.5, 2.0)),
    ),
}

_TRIATHLETE = EXAMPLES["triathlon_winter"]
_RUNNER = EXAMPLES["half_marathon"]


def _block(
    title: str, base: Example, focus: Focus, weeks: int, sport: str, races: tuple[SideRace, ...] = ()
) -> Example:
    block = TrainingBlock(sport, focus, weeks, base.start)
    return Example(title, None, base.profile, base.start, base.history, block, races)


# What the blocks were asked for: triathlon training without a race, and three runs on the way
BLOCKS: dict[str, Example] = {
    "triathlon_base_with_runs": _block(
        "Triathlon ohne Rennen, 12 Wochen Grundlage, dazu drei Läufe",
        _TRIATHLETE,
        Focus.BASE,
        12,
        "triathlon",
        (
            SideRace("running", "5k", date(2027, 1, 17), "Winterlauf"),
            SideRace("running", "10k", date(2027, 2, 13), "Stadtlauf"),
            SideRace("running", "half", date(2027, 3, 7), "Halbmarathon"),
        ),
    ),
    "running_vo2max": _block("Laufen, 8 Wochen VO2max", _RUNNER, Focus.VO2MAX, 8, "running"),
    "triathlon_threshold": _block("Triathlon, 12 Wochen Schwelle", _TRIATHLETE, Focus.THRESHOLD, 12, "triathlon"),
    "running_return": _block("Laufen, 12 Wochen Wiedereinstieg", _RUNNER, Focus.RETURN, 12, "running"),
    "triathlon_maintain": _block("Triathlon, 4 Wochen Form halten", _TRIATHLETE, Focus.MAINTAIN, 4, "triathlon"),
    "marathon_on_the_way": replace(
        EXAMPLES["triathlon_winter"],
        title="Triathlon am 11.07.2027 mit einem Marathon und einem Sprint davor",
        races=(
            SideRace("running", "marathon", date(2027, 4, 18), "Frühlingsmarathon"),
            SideRace("triathlon", "sprint", date(2027, 6, 13), "Sprint"),
        ),
    ),
}
