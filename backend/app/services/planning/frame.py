"""The season as a frame: phases back from the goal, hours a week, and which means carry which discipline."""

from __future__ import annotations

from datetime import date, timedelta

from .model import Discipline, Goal, Means, Modality, Phase, Profile, SeasonFrame, WeekFrame, Zones
from .rules import Format, Rules


def monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


def build_frame(goal: Goal, profile: Profile, rules: Rules, start: date) -> SeasonFrame:
    """Every week from the one holding `start` to the one holding the goal."""
    fmt = rules.format(goal.sport, goal.format)
    first, last = monday(start), monday(goal.day)
    count = (last - first).days // 7 + 1
    if count < 1:
        raise ValueError("the goal lies before the start")

    phases = _phases(count, fmt, rules)
    volumes = _volumes(phases, fmt, profile, rules)
    strength = Modality.STRENGTH in {m.modality for m in profile.means}

    weeks = []
    for index, (phase, (hours, recovery, factor)) in enumerate(zip(phases, volumes, strict=True)):
        week_start = first + timedelta(weeks=index)
        race = index == count - 1
        minutes = round(hours * 60)
        tid = rules.tid(phase, fmt)
        # A week belongs to the month of its Thursday
        month = (week_start + timedelta(days=3)).month
        allocation, notes = _allocate(minutes, tid, fmt, phase, month, profile, rules)
        why = ["phases_layout", "tid_presets", "progression_weekly_ramp"]
        if phase in (Phase.SPECIFIC, Phase.TAPER):
            why.append("tid_phase_shift")
        if phase is Phase.TAPER:
            why.append("taper_volume")
        if recovery:
            why.append("progression_recovery_week")
        if len(fmt.weights) > 1:
            why.append("triathlon_split")
        weeks.append(
            WeekFrame(
                index=index,
                start=week_start,
                phase=phase,
                minutes=sum(sum(by.values()) for by in allocation.values()),
                tid=tid,
                allocation=allocation,
                recovery=recovery,
                race_day=goal.day if race else None,
                volume_factor=factor,
                strength_sessions=_strength(phase, race, rules) if strength else 0,
                why=tuple(why),
                notes=tuple(notes),
            )
        )
    return SeasonFrame(goal=goal, rules_version=rules.version, weeks=tuple(weeks))


def _phases(count: int, fmt: Format, rules: Rules) -> list[Phase]:
    """Counted back from the goal: taper, specific, build; what is left in front is general."""
    taper = min(fmt.taper_weeks, count)
    specific = min(rules["phases"]["specific_weeks"], count - taper)
    build = min(rules["phases"]["build_weeks"], count - taper - specific)
    general = count - taper - specific - build
    return [Phase.GENERAL] * general + [Phase.BUILD] * build + [Phase.SPECIFIC] * specific + [Phase.TAPER] * taper


def _volumes(phases: list[Phase], fmt: Format, profile: Profile, rules: Rules) -> list[tuple[float, bool, float]]:
    """Hours, whether it is a recovery week, and the taper factor, for each week.

    The level starts where the athlete is, rises evenly to the peak at the first specific week and
    stays there; no step is larger than the rule allows.
    """
    progression = rules["progression"]
    peak = profile.hours_peak
    now = min(profile.hours_now, peak)
    full = [p for p in phases if p is not Phase.TAPER]
    peak_at = next((i for i, p in enumerate(full) if p is Phase.SPECIFIC), len(full) - 1)

    out: list[tuple[float, bool, float]] = []
    level = now
    for i in range(len(full)):
        recovery = (
            progression["recovery_enabled"]
            and i % progression["recovery_every"] == progression["recovery_every"] - 1
            and i != len(full) - 1
        )
        if i and not recovery:
            # The step is measured against the last full week; a recovery week is no step up
            wanted = now + (peak - now) * min(1.0, i / max(1, peak_at))
            level = max(level, min(wanted, level * (1 + progression["max_weekly_increase"])))
        out.append((level * progression["recovery_factor"] if recovery else level, recovery, 1.0))

    taper = len(phases) - len(full)
    if taper:
        factors = rules["taper"]["factors"][str(fmt.taper_weeks)][-taper:]
        out += [(level * factor, False, factor) for factor in factors]
    return out


def _strength(phase: Phase, race: bool, rules: Rules) -> int:
    sessions = rules["strength"]["sessions"]
    return sessions["race_week"] if race else sessions[phase.value]


def _allocate(
    minutes: int, tid: Zones, fmt: Format, phase: Phase, month: int, profile: Profile, rules: Rules
) -> tuple[dict[Discipline, dict[Modality, int]], list[str]]:
    """Which means carry which discipline this week.

    Everything hard stays in the discipline's own means. Other means may take a share of the easy
    minutes, limited by the phase and by how close they are to the discipline. A means that would
    get less than one sensible session is left out, and the others share again.
    """
    means = [m for m in profile.means if m.available(month) and m.modality not in (Modality.STRENGTH, Modality.OTHER)]
    own = {m for d in fmt.weights for m in rules.specific(d)}
    left_out: set[Modality] = set()
    while True:
        allocation, notes = _share(minutes, tid, fmt, phase, [m for m in means if m.modality not in left_out], rules)
        totals: dict[Modality, int] = {}
        for by in allocation.values():
            for modality, value in by.items():
                totals[modality] = totals.get(modality, 0) + value
        small = [
            m.modality
            for m in means
            if m.modality not in own and 0 < totals.get(m.modality, 0) < rules.modality(m.modality)["min"]
        ]
        if not small:
            break
        # One at a time, the least preferred first: the others may then get enough
        left_out.add(small[-1])

    for m in means:
        got = totals.get(m.modality, 0)
        if m.min_sessions and got < m.min_sessions * rules.modality(m.modality)["min"]:
            notes.append(f"min_not_met:{m.modality.value}")
        elif not got and m.modality not in own and rules.cap("total", phase) > 0:
            notes.append(f"unused:{m.modality.value}")
    if any(m not in own for m in totals):
        notes.append("substituted")
    return allocation, notes


def _share(
    minutes: int, tid: Zones, fmt: Format, phase: Phase, means: list[Means], rules: Rules
) -> tuple[dict[Discipline, dict[Modality, int]], list[str]]:
    own = {m for d in fmt.weights for m in rules.specific(d)}
    # What a means can take at most, over all disciplines, if the athlete set a limit
    room = {
        m.modality: m.max_sessions * rules.modality(m.modality)["easy_max"] if m.max_sessions is not None else 10**9
        for m in means
    }
    allocation: dict[Discipline, dict[Modality, int]] = {}
    notes: list[str] = []

    def possible(discipline: Discipline) -> bool:
        return any(rules.transfer_class(discipline, m.modality) != "none" for m in means)

    # A discipline nothing can stand in for is left out for now; its time goes to the others
    weights = {d: w for d, w in fmt.weights.items() if possible(d)}
    notes += [f"dropped:{d.value}" for d in fmt.weights if d not in weights]

    for discipline, weight in weights.items():
        total = minutes * weight / sum(weights.values())
        # What other means may share: the easy minutes that are not the warm-up and pauses of a hard session
        easy = total * max(0.0, tid.low - rules["transfer"]["hard_overhead"] * (tid.mid + tid.high))
        specific = [m for m in rules.specific(discipline) if m in room]
        wish = {m.modality: m.min_sessions * rules.modality(m.modality)["min"] for m in means}
        others = [
            (m.modality, rules.transfer_class(discipline, m.modality))
            for m in means
            if m.modality not in own and rules.transfer_class(discipline, m.modality) in ("near", "general")
        ]
        given: dict[Modality, float] = {}

        if not specific:
            # Nothing of its own is available: the other means share all of it, as far as they have room
            left = total
            for position, (modality, _) in enumerate(others):
                take = min(left / (len(others) - position), room[modality])
                if take >= rules.modality(modality)["min"]:
                    given[modality] = take
                    room[modality] -= take
                    left -= take
            notes.append(f"specific_unavailable:{discipline.value}" if given else f"dropped:{discipline.value}")
            if given and left > 1:
                notes.append(f"shortened:{discipline.value}")
        else:
            budget = easy * rules.cap("total", phase)
            if discipline in (Discipline.RUN, Discipline.TRAIL):
                # Keep enough running for the number of runs the rule asks for
                keep = min(total, rules["run"]["min_sessions"] * rules.modality(specific[0])["min"])
                budget = max(0.0, min(budget, total - keep))
            by_class = {"near": easy * rules.cap("near", phase), "general": easy * rules.cap("general", phase)}
            taken = 0.0
            for position, (modality, klass) in enumerate(others):
                # An even share for each of the means still to come; more if the athlete asked for a minimum
                even = (budget - taken) / (len(others) - position)
                take = min(max(even, wish[modality]), budget - taken, by_class[klass], room[modality])
                if take > 0:
                    given[modality] = take
                    room[modality] -= take
                    by_class[klass] -= take
                    wish[modality] = max(0.0, wish[modality] - take)
                    taken += take
            rest = total - taken
            if len(specific) > 1:
                second = min((easy - taken) * rules["transfer"]["secondary_share"], room[specific[1]])
                if second >= rules.modality(specific[1])["min"]:
                    given[specific[1]] = second
                    room[specific[1]] -= second
                    rest -= second
            main = next((m for m in means if m.modality is specific[0]), None)
            if main is not None and main.max_sessions is not None:
                # The athlete limits the sessions of the discipline's own means: more than fits in them is not planned
                info = rules.modality(specific[0])
                most = main.max_sessions * max(info["long_cap"], info["easy_max"])
                if rest > most:
                    rest = most
                    notes.append(f"shortened:{discipline.value}")
            given[specific[0]] = rest

        if given:
            allocation[discipline] = {m: round(v) for m, v in given.items() if round(v) > 0}
    return allocation, notes
