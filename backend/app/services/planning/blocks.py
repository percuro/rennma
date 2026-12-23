"""Weeks without a race: what they work on, how much, and which block comes next.

A block has a focus and a length. Threshold and VO2max carry a block for a limited number of weeks
only; a longer one has base weeks in front. Every fourth week is lighter, and so is the last.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from .frame import allocate, monday
from .model import Focus, Modality, Phase, Profile, SeasonFrame, TrainingBlock, WeekFrame, Zones
from .rules import Rules


def build_block(block: TrainingBlock, profile: Profile, rules: Rules) -> SeasonFrame:
    """Every week of the block as a frame, for build_week like the weeks towards a race."""
    if block.weeks < 1:
        raise ValueError("a block has at least one week")
    fmt = rules.block_format(block.sport)
    first = monday(block.start)
    parts = _parts(block.focus, block.weeks, rules)
    strength = Modality.STRENGTH in {m.modality for m in profile.means}

    weeks = []
    for index, (part, (hours, recovery)) in enumerate(zip(parts, _hours(parts, block, profile, rules), strict=True)):
        start = first + timedelta(weeks=index)
        entry = rules["focus"][part.focus.value]
        phase = Phase(entry["phase"])
        stage = next(s for s in reversed(entry["stages"]) if s["from_week"] <= part.week)
        tid = Zones(**stage["tid"])
        # A week belongs to the month of its Thursday
        month = (start + timedelta(days=3)).month
        allocation, notes = allocate(round(hours * 60), tid, fmt, phase, month, profile, rules)
        why = ["block_length", entry["rule"], "progression_weekly_ramp"]
        if part.focus is not block.focus:
            why.append("block_lead_in")
        if recovery:
            why.append("progression_recovery_week")
        if len(fmt.weights) > 1:
            why.append("triathlon_split")
        weeks.append(
            WeekFrame(
                index=index,
                start=start,
                phase=phase,
                minutes=sum(sum(by.values()) for by in allocation.values()),
                tid=tid,
                allocation=allocation,
                recovery=recovery,
                strength_sessions=entry["strength"] if strength else 0,
                why=tuple(why),
                notes=tuple(notes),
                focus=part.focus,
                hard_limit=tuple(stage["hard"]),
                gentle=stage.get("gentle", False),
                restart_share=entry.get("restart_share"),
            )
        )
    return SeasonFrame(goal=None, rules_version=rules.version, weeks=tuple(weeks), block=block)


@dataclass(frozen=True)
class _Part:
    """One week of a block: the focus it belongs to, and its number within it, from 1."""

    focus: Focus
    week: int


def _parts(focus: Focus, weeks: int, rules: Rules) -> list[_Part]:
    entry = rules["focus"][focus.value]
    core = min(weeks, entry["core_weeks"])
    rest = weeks - core
    own = [_Part(focus, i + 1) for i in range(core)]
    if "lead" in entry:
        return [_Part(Focus(entry["lead"]), i + 1) for i in range(rest)] + own
    return own + [_Part(Focus(entry.get("then", focus)), i + 1) for i in range(rest)]


def _hours(parts: list[_Part], block: TrainingBlock, profile: Profile, rules: Rules) -> list[tuple[float, bool]]:
    """Hours of each week and whether it is a lighter one.

    A focus starts at its share of the hours the athlete trains now, or where the one before it
    stopped if that is more, and grows evenly; no step is larger than the rule for every plan allows.
    """
    progression = rules["progression"]
    now = min(block.hours or profile.hours_now, max(profile.hours_peak, profile.hours_now))
    most = max(profile.hours_peak, now)
    out: list[tuple[float, bool]] = []
    level = 0.0
    reached = 0.0
    before: Focus | None = None
    for i, part in enumerate(parts):
        entry = rules["focus"][part.focus.value]
        if part.focus is not before:
            # The volume of the weeks in front is kept, not given back
            reached = max(level, entry["start"] * now)
            before = part.focus
        wanted = min(reached + entry["weekly"] * now * (part.week - 1), max(entry["end"] * now, reached), most)
        recovery = i % progression["recovery_every"] == progression["recovery_every"] - 1
        if not recovery:
            level = min(wanted, level * (1 + progression["max_weekly_increase"])) if level else wanted
        out.append(((level or wanted) * (progression["recovery_factor"] if recovery else 1.0), recovery))
    return out


# ---- the next block -------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Lately:
    """What the last weeks looked like, as far as the suggestion needs it.

    week_hours: endurance hours of the last weeks, newest last, only full weeks; empty if nothing is known.
    hard_share: share of the time above the first threshold in the weeks looked at; None if unknown.
    race_day, race_minutes: the last main race.
    last_focus: of the block before, once it is over.
    """

    today: date
    usual_hours: float
    week_hours: tuple[float, ...] = ()
    hard_share: float | None = None
    race_day: date | None = None
    race_minutes: int = 0
    last_focus: Focus | None = None


@dataclass(frozen=True)
class FocusSuggestion:
    """reason: a code with the numbers it rests on; the interface turns it into a sentence."""

    focus: Focus
    weeks: int
    reason: str
    numbers: dict[str, int]


_NEXT = {
    Focus.RETURN: Focus.BASE,
    Focus.BASE: Focus.THRESHOLD,
    Focus.THRESHOLD: Focus.VO2MAX,
    Focus.VO2MAX: Focus.BASE,
    Focus.MAINTAIN: Focus.BASE,
}


def suggest_focus(lately: Lately, rules: Rules) -> FocusSuggestion:
    """The focus the last weeks speak for, and why. An opinion with fixed rules, not a finding."""
    book = rules["suggestion"]

    def pick(focus: Focus, reason: str, **numbers: float) -> FocusSuggestion:
        weeks = rules["focus"][focus.value]["suggested"]
        return FocusSuggestion(focus, weeks, reason, {k: round(v) for k, v in numbers.items()})

    if lately.race_day is not None:
        since = (lately.today - lately.race_day).days
        short, long = book["after_race_days"]
        if 0 <= since <= (long if lately.race_minutes >= book["long_race_minutes"] else short):
            return pick(Focus.RETURN, "after_race", days=since)
    if not lately.week_hours:
        if lately.last_focus is not None:
            return pick(_NEXT[lately.last_focus], f"after_{lately.last_focus.value}")
        return pick(Focus.BASE, "nothing_known")
    last = lately.week_hours[-3:]
    share = sum(last) / len(last) / lately.usual_hours
    if share < book["break_share"]:
        return pick(Focus.RETURN, "after_break", percent=share * 100)
    if lately.hard_share is not None and lately.hard_share > book["hard_above"]:
        return pick(Focus.BASE, "much_hard", percent=lately.hard_share * 100)
    # A block that was light on purpose says nothing about the time there is
    if share < book["less_share"] and lately.last_focus not in (Focus.MAINTAIN, Focus.RETURN):
        return pick(Focus.MAINTAIN, "little_time", percent=share * 100)
    if lately.last_focus is not None:
        return pick(_NEXT[lately.last_focus], f"after_{lately.last_focus.value}")
    if lately.hard_share is not None and lately.hard_share < book["easy_below"]:
        return pick(Focus.VO2MAX, "almost_all_easy", percent=lately.hard_share * 100)
    if lately.hard_share is None:
        return pick(Focus.BASE, "no_heart_rate")
    return pick(Focus.THRESHOLD, "steady_mix", percent=lately.hard_share * 100)
