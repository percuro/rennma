"""One week of the frame turned into sessions on days."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import timedelta
from itertools import combinations

from . import races as side_races
from .model import (
    RUN_LIKE,
    Discipline,
    History,
    Kind,
    Modality,
    Phase,
    Profile,
    Session,
    SideRace,
    WeekFrame,
    WeekPlan,
    Zones,
)
from .races import RaceWeek
from .rules import Rules

_NO_LIMIT = 10**9


@dataclass
class _Draft:
    """A session while it is still being shaped and has no day."""

    modality: Modality
    kind: Kind
    minutes: float
    discipline: Discipline | None = None
    work: float = 0.0
    reps: int = 0
    rep_minutes: int = 0
    day: int | None = None
    tags: list[str] = field(default_factory=list)
    why: list[str] = field(default_factory=list)

    @property
    def hard(self) -> bool:
        return self.kind in (Kind.THRESHOLD, Kind.INTERVALS)


def build_week(
    frame: WeekFrame,
    profile: Profile,
    rules: Rules,
    history: History | None = None,
    races: Sequence[SideRace] = (),
) -> WeekPlan:
    """The sessions of one week.

    history tells what was really done: the longest run of the last 30 days limits every run, and
    the hours of the last weeks limit this one. Without history the planner is careful with runs
    and takes the frame's hours as they are.

    races: the side races of the season, also those of the weeks beside this one. The race is a hard
    session of its week, the days around it get lighter; without one near, nothing changes.
    """
    history = history or History()
    sess = rules["sessions"]
    notes: list[str] = []
    factor = frame.volume_factor
    # In a taper week sessions get shorter, but not below a length that is still worth going out for
    scale = max(min(1.0, factor), sess["shortest_scale"])
    limits = {m.modality: m.max_sessions for m in profile.means if m.max_sessions is not None}

    allocation = {d: {m: float(v) for m, v in by.items()} for d, by in frame.allocation.items()}
    if history.recent_week_hours and frame.phase is not Phase.TAPER:
        progression = rules["progression"]
        most = max(history.recent_week_hours) * 60 * (1 + progression["max_weekly_increase"])
        # After weeks with little or nothing the way back starts at a share of the planned week, not at nothing
        most = max(most, (frame.restart_share or progression["restart_share"]) * frame.minutes)
        if frame.minutes > most:
            allocation = {d: {m: v * most / frame.minutes for m, v in by.items()} for d, by in allocation.items()}
            notes.append("scaled_to_history")
    total = sum(sum(by.values()) for by in allocation.values())

    low_volume = total / factor / 60 < rules["hard_days"]["low_volume_below_hours"]
    long_scale = scale
    raced = side_races.around(frame.start, races, rules)
    near = raced.near
    if raced:
        allocation = side_races.make_room(allocation, profile.days, raced)
        total = sum(sum(by.values()) for by in allocation.values())
        # Easy and hard sessions may be shorter then, a long one is long or is none
        long_scale, scale = 1.0, min(scale, sess["shortest_scale"])
        notes += [f"side_race_{side}" for side in ("before", "after") if getattr(raced, side)]
    race_sessions = side_races.sessions(raced, frame.start, profile, rules)

    left: dict[Modality, float] = {}
    for by in allocation.values():
        for modality, minutes in by.items():
            left[modality] = left.get(modality, 0.0) + minutes
    serves = {m: max(allocation, key=lambda d, m=m: allocation[d].get(m, 0.0)) for m in left}
    granted = dict(left)  # what each means has to place; compared with the sessions at the end

    # ---- days ----
    race_weekday = frame.race_day.weekday() if frame.race_day else None
    days = sorted(set(profile.days))
    if race_weekday is not None:
        # Nothing on race day or after it, and the day before stays free
        days = [d for d in days if d < race_weekday - 1]
    days = [d for d in days if d not in raced.days and near.get(d, 1) > 0]
    if not days or total <= 0:
        return WeekPlan(frame=frame, sessions=tuple(race_sessions), notes=tuple(notes))
    long_day = profile.long_day if profile.long_day in days else days[-1]
    # A long session needs its usual day: with a race on it or near it there is none this week
    usual_long_day = not raced or (profile.long_day in days and profile.long_day not in near)
    long_week = frame.race_day is None and not frame.gentle and usual_long_day

    run_cap = _NO_LIMIT
    if RUN_LIKE & left.keys():
        longest = history.longest_run_min_30d
        run_cap = (
            math.floor(longest * rules["run"]["spike_factor"]) if longest else rules["run"]["unknown_history_cap_min"]
        )
        if not longest:
            notes.append("run_history_unknown")

    def upper(modality: Modality, key: str) -> float:
        info = rules.modality(modality)
        # In race week no session is longer than an ordinary easy one
        most = min(info[key], info["typical"]) if frame.race_day else info[key]
        if key == "long_cap" and frame.phase is Phase.TAPER:
            # The long session shrinks with the taper
            step = sess["round_to"]
            most = max(step * math.floor(most * factor / step), min(info["easy_max"], most))
        return min(most, run_cap if modality in RUN_LIKE else _NO_LIMIT)

    drafts: list[_Draft] = []
    longs: list[_Draft] = []

    def full(modality: Modality) -> bool:
        """Whether this means already has as many sessions as the athlete allows."""
        return modality in limits and sum(1 for x in drafts + longs if x.modality is modality) >= limits[modality]

    run_goal = bool({Discipline.RUN, Discipline.TRAIL} & allocation.keys())
    # The means that should keep room for a long session: the own means of every discipline that is large enough
    long_means: set[Modality] = set()
    if long_week:
        for discipline, by in allocation.items():
            own = [m for m in by if rules.transfer_class(discipline, m) == "specific" and rules.modality(m)["long_cap"]]
            if own and sum(by.values()) >= sess["long_min_weight"] * total:
                long_means.add(max(own, key=lambda m, by=by: by[m]))

    def spare(modality: Modality, keep_long: bool = False, new: bool = True) -> float:
        """What a session may take of this means; new=False for one that is already counted among the sessions.

        Running keeps enough back for the runs the rule asks for; with keep_long, a means that is
        to have a long session keeps room for it.
        """
        back = 0.0
        if run_goal and modality in RUN_LIKE:
            runs = sum(1 for x in drafts + longs if x.modality in RUN_LIKE)
            # A run in the other of the two running means counts as well
            runs += sum(
                1 for m in RUN_LIKE if m is not modality and left.get(m, 0.0) >= rules.modality(m)["min"] * scale
            )
            still = max(0, rules["run"]["min_sessions"] - runs - (1 if new else 0))
            back = still * rules.modality(modality)["min"] * scale
        if keep_long and modality in long_means and not any(x.modality is modality for x in longs):
            back = max(back, sess["long_min"] * long_scale)
        return max(0.0, left[modality] - back)

    def lend(discipline: Discipline, modality: Modality, need: float) -> None:
        """The own means of one discipline share their minutes: what a hard session lacks comes from the other."""
        for other in allocation[discipline]:
            if other is modality or rules.transfer_class(discipline, other) != "specific" or need <= 0:
                continue
            move = min(need, max(0.0, left[other] - rules.modality(other)["min"] * scale))
            left[other] -= move
            left[modality] += move
            granted[other] -= move
            granted[modality] += move
            need -= move

    def fits(modality: Modality, keep_long: bool, already: float = 0.0) -> float:
        """The longest a hard session of this means may be: what is spare, and for a run never past its limit.

        Only the limit for runs may give a length off the five-minute grid: rounding it down would
        stop the longest run from ever growing.
        """
        step = sess["round_to"]
        room = step * math.floor((already + spare(modality, keep_long, new=not already)) / step)
        return min(room, run_cap if modality in RUN_LIKE else _NO_LIMIT)

    # ---- hard sessions ----
    hard = rules["hard_days"]
    hard_max = hard["max_low_volume"] if low_volume else hard["max_default"]
    per_day = 1 if len(allocation) == 1 else sess["max_per_day"]
    if frame.hard_limit is not None:
        hard_max = min(hard_max, frame.hard_limit[0 if low_volume else 1])
        per_day = 1 if low_volume else per_day
    # A race takes the place of a hard day
    hard_max = max(0, hard_max - len(raced.here))
    # What the days cannot hold (a sport once a day, a run no longer than its limit) will not be done:
    # the hard work is measured against the rest, so that the week does not become harder than planned
    holds = {m: len(days) * upper(m, "easy_max") + max(0.0, upper(m, "long_cap") - upper(m, "easy_max")) for m in left}
    doable = total - sum(max(0.0, left[m] - holds[m]) for m in left)
    high_total, mid_total = doable * frame.tid.high, doable * frame.tid.mid
    if raced.here:
        # Measured over the whole week, the race counts like one full hard session
        ran = [s.zones for s in race_sessions]
        high_total = (doable + raced.minutes) * frame.tid.high - sum(min(z.high, sess["max_high_work"]) for z in ran)
        mid_total = (doable + raced.minutes) * frame.tid.mid - sum(min(z.mid, sess["max_mid_work"]) for z in ran)
        high_total, mid_total = max(0.0, high_total), max(0.0, mid_total)
    # As many sessions as a full week would have; a few minutes over the most a session holds do not make another one
    high_full, mid_full = high_total / factor, mid_total / factor
    n_high = math.ceil(high_full / sess["max_high_work"] - 0.1) if high_full >= sess["min_high_work"] else 0
    n_mid = math.ceil(mid_full / sess["max_mid_work"] - 0.1) if mid_full >= sess["min_mid_work"] else 0
    if frame.hard_limit is not None and not (n_high and n_mid):
        # A focus on one kind of hard work wants it that often, in shorter sessions if need be
        n_high = n_high and max(n_high, min(hard_max, int(high_full / sess["min_high_work"])))
        n_mid = n_mid and max(n_mid, min(hard_max, int(mid_full / sess["min_mid_work"])))

    # Sunday is never hard when Monday is a training day: no two hard days in a row across weeks
    candidates = [d for d in days if not (d == 6 and 0 in profile.days)]
    if race_weekday is not None:
        candidates = [d for d in candidates if d != race_weekday - 1]
    candidates = [d for d in candidates if d not in near]
    # One hard session a day as long as the days allow; two only when there are more sessions than hard days
    hard_days = _pick_hard_days(candidates, long_day, min(hard_max, n_high + n_mid), n_high + n_mid, per_day)
    slots = len(hard_days) * per_day
    if n_high + n_mid > slots:
        # Fewer hard sessions than the distribution asks for: keep the ones that lose the least work

        def lost(option: tuple[int, int]) -> float:
            high, mid = option
            return max(0.0, high_full - high * sess["max_high_work"]) + max(0.0, mid_full - mid * sess["max_mid_work"])

        options = [(h, m) for h in range(n_high + 1) for m in range(n_mid + 1) if h + m <= slots]
        both = n_high > 0 and n_mid > 0 and slots >= 2
        n_high, n_mid = min(options, key=lambda o: (both and 0 in o, lost(o), -(o[0] + o[1]), -o[0]))
        if frame.focus is None and not raced:
            notes.append("hard_capped")

    wanted = []
    for i in range(max(n_high, n_mid)):
        if i < n_high:
            wanted.append((Kind.INTERVALS, high_total / n_high))
        if i < n_mid:
            wanted.append((Kind.THRESHOLD, mid_total / n_mid))
    weights = {d: sum(by.values()) for d, by in allocation.items()}
    turns = _weighted_turns(weights, len(wanted), offset=frame.index * max(1, len(wanted)))

    load = dict.fromkeys(days, 0)  # sessions on a day
    # Too little for a session of its own goes to the sessions of its kind, if there are any
    lacking = {Kind.INTERVALS: 0.0 if n_high else high_total, Kind.THRESHOLD: 0.0 if n_mid else mid_total}
    for (kind, work), first in zip(wanted, turns, strict=True):
        order = [first] + [d for d in allocation if d != first]
        placed = None
        # First with room kept for the long sessions; if no discipline can take it then, without
        for keep_long in (True, False):
            for discipline in order:
                own = [m for m in allocation[discipline] if rules.transfer_class(discipline, m) == "specific"]
                choice = [m for m in own or allocation[discipline] if not full(m)]
                if not choice:
                    continue
                modality = max(choice, key=lambda m: left[m])
                day = next(
                    (
                        d
                        for d in sorted(hard_days, key=lambda d: (load[d], d))
                        if load[d] < per_day and not _has(drafts, d, modality)
                    ),
                    None,
                )
                draft = _Draft(modality, kind, 0, discipline, day=day)
                if day is not None:
                    lend(discipline, modality, _length(draft, work, scale, rules) - spare(modality, keep_long))
                if day is not None and _size(draft, work, fits(modality, keep_long), scale, rules):
                    placed = draft
                    break
            if placed:
                break
        if placed is None:
            lacking[kind] += work
            continue
        lacking[kind] += max(0.0, work - placed.work)
        load[placed.day] += 1
        left[placed.modality] -= placed.minutes
        drafts.append(placed)

    # Work that found no place goes to the hard sessions of its kind that are there, as far as they have room
    for kind, lack in lacking.items():
        for keep_long in (True, False):
            for draft in sorted((x for x in drafts if x.kind is kind), key=lambda x: x.work):
                if lack < 2:
                    break
                before = (draft.work, draft.minutes)
                if _size(draft, draft.work + lack, fits(draft.modality, keep_long, draft.minutes), scale, rules):
                    lack -= draft.work - before[0]
                    left[draft.modality] -= draft.minutes - before[1]
        lacking[kind] = lack

    # What is left of one of a discipline's own means and too short for a session goes to the other one
    for discipline, by in allocation.items():
        own = [m for m in by if rules.transfer_class(discipline, m) == "specific"]
        for modality in own:
            others = [m for m in own if m is not modality and not full(m)]
            if others and 0 < left[modality] < rules.modality(modality)["min"] * scale:
                other = max(others, key=lambda m: left[m])
                left[other] += left[modality]
                granted[other] += left[modality]
                granted[modality] -= left[modality]
                left[modality] = 0.0

    # ---- long sessions ----
    if long_week:
        for discipline, by in sorted(allocation.items(), key=lambda item: -sum(item[1].values())):
            if discipline is Discipline.SWIM or sum(by.values()) < sess["long_min_weight"] * total:
                continue
            own = [m for m in by if m in RUN_LIKE] if discipline in (Discipline.RUN, Discipline.TRAIL) else []
            modality = max(own or by, key=lambda m: left[m])
            if any(x.modality is modality for x in longs) or full(modality):
                continue
            info, limit = rules.modality(modality), upper(modality, "long_cap")
            minutes = min(max(sess["long_share"] * by[modality], sess["long_min"] * long_scale), limit, spare(modality))
            remains = spare(modality) - minutes
            if 0 < remains < info["min"] * scale and minutes + remains <= limit:
                # What would be left is too short for a session of its own
                minutes += remains
            if minutes < min(sess["long_min"] * long_scale, limit) or minutes < info["min"] * scale:
                continue
            draft = _Draft(modality, Kind.LONG, _round(minutes, sess, upper(modality, "long_cap")), discipline)
            left[modality] -= draft.minutes
            longs.append(draft)

    # ---- a short run off the bike ----
    brick = None
    tri = rules["triathlon"]
    if (
        frame.phase.value in tri["brick_phases"]
        and frame.race_day is None
        and {Discipline.BIKE, Discipline.RUN} <= allocation.keys()
        and left.get(Modality.RUN, 0.0) >= tri["brick_minutes"]
        and left.get(Modality.BIKE, 0.0) + sum(x.minutes for x in drafts + longs if x.modality is Modality.BIKE) > 0
    ):
        brick = _Draft(Modality.RUN, Kind.EASY, _round(tri["brick_minutes"], sess, run_cap), Discipline.RUN)
        left[Modality.RUN] -= brick.minutes

    # ---- easy sessions ----
    easies: list[_Draft] = []

    def absorb(modality: Modality, rest: float, pool: list[_Draft]) -> float:
        """Add minutes that make no session of their own to sessions of the same means. Returns what did not fit."""
        hosts = sorted((x for x in pool if x.modality is modality), key=lambda x: (x.hard, x.minutes))
        for host in hosts:
            add = min(rest, max(0.0, _limit(host, upper) - host.minutes))
            if add >= sess["round_to"] / 2:
                before = host.minutes
                host.minutes = _round(before + add, sess, _limit(host, upper))
                rest -= host.minutes - before
        return rest

    for modality, rest in left.items():
        info = rules.modality(modality)
        if rest < 1:
            continue
        most = upper(modality, "easy_max")
        if frame.gentle:
            most = min(most, info["typical"])
        # With nothing but lighter days, none of them carries more than its share
        lightest = info["min"] * sess["shortest_scale"]
        most = min(most, max(lightest, max(near.get(d, math.inf) for d in days) * info["typical"]))
        count = max(math.ceil(rest / most), round(rest / factor / info["typical"]), 1)
        # Fewer, longer sessions rather than ones below the shortest sensible length, unless a limit forbids longer
        while count > math.ceil(rest / most) and rest / count < info["min"] * scale:
            count -= 1
        if raced:
            count = min(count, max(1, math.floor(rest / lightest)))
        if modality in limits:
            there = sum(1 for x in drafts + longs + ([brick] if brick else []) if x.modality is modality)
            count = min(count, max(0, limits[modality] - there))
        planned = min(rest, count * most)
        if count == 0 or (count == 1 and planned < info["min"] * scale):
            # Too little for a session of its own, or no session left to have: add it to one that is there
            planned, count = 0.0, 0
        if rest - planned >= 1:
            absorb(modality, rest - planned, longs + easies + drafts)
        even = frame.gentle or raced
        if count > 1 and not even and modality in RUN_LIKE and not any(x.modality in RUN_LIKE for x in longs):
            # No long run this week: one run is as long as it may be, so that the longest run does not shrink
            first = min(most, max(planned / count, planned - (count - 1) * info["min"] * scale))
            easies.append(_Draft(modality, Kind.EASY, _round(first, sess, most), serves[modality]))
            planned, count = planned - first, count - 1
        for _ in range(count):
            easies.append(_Draft(modality, Kind.EASY, _round(planned / count, sess, most), serves[modality]))

    # A means that was to have a long session and got none: its longest easy one takes that place
    for modality in sorted(long_means - {x.modality for x in longs}, key=lambda m: m.value):
        ordinary = [
            x
            for x in easies
            if x.modality is modality and x.minutes >= rules.modality(modality)["typical"] * long_scale
        ]
        if ordinary and frame.race_day is None and serves[modality] not in {x.discipline for x in longs}:
            longest = max(ordinary, key=lambda x: x.minutes)
            easies.remove(longest)
            longest.kind = Kind.LONG
            longs.append(longest)

    # ---- days for long and easy sessions ----
    most_a_day = sess["max_per_day"]
    for i, draft in enumerate(sorted(longs, key=lambda x: -x.minutes)):
        calm = [d for d in days if d not in hard_days and d != long_day and d not in near]
        before = [d for d in calm if d == long_day - 1]
        # Not the day after a hard session of the same kind, and away from the other long session
        after_hard = {x.day + 1 for x in drafts if x.hard and x.modality is draft.modality and x.day is not None}
        order = (
            [long_day]
            if i == 0
            else before + sorted(calm, key=lambda d: (load[d], d in after_hard, -abs(d - long_day)))
        )
        order += sorted((d for d in days if d not in near), key=lambda d: load[d])
        day = next((d for d in order if load[d] < most_a_day and not _has(drafts, d, draft.modality)), None)
        if day is None:
            easies.append(_Draft(draft.modality, Kind.EASY, draft.minutes, draft.discipline))
            continue
        draft.day = day
        load[day] += 1
        drafts.append(draft)

    def ride_day() -> int | None:
        rides = sorted(
            (x for x in drafts if x.modality is Modality.BIKE), key=lambda x: (x.kind is not Kind.LONG, not x.hard)
        )
        rides = [x for x in rides if x.day not in near]
        return next((x.day for x in rides if load[x.day] < most_a_day and not _has(drafts, x.day, Modality.RUN)), None)

    def place_brick() -> bool:
        day = ride_day()
        if brick is None or brick.day is not None or day is None:
            return False
        brick.day = day
        brick.tags.append("brick")
        brick.why.append("triathlon_brick")
        load[day] += 1
        drafts.append(brick)
        return True

    place_brick()

    rest_day = None
    if sess["rest_day_if_all_days"] and len(set(profile.days)) == 7 and frame.race_day is None:
        after = (long_day + 1) % 7
        free = [d for d in days if d not in hard_days and d != long_day and load[d] == 0]
        rest_day = after if after in free else (free[0] if free else None)

    def room_on(day: int) -> bool:
        """One session on a day near a race, two on any other."""
        return load[day] < (1 if day in near else most_a_day)

    # Near a race there may be too few days: then every sport comes once before one comes twice
    seen: Counter[Modality] = Counter()
    turns: list[tuple[int, _Draft]] = []
    for draft in easies:
        turns.append((seen[draft.modality], draft))
        seen[draft.modality] += 1 if raced else 0
    for _, draft in sorted(turns, key=lambda t: (t[0], -t[1].minutes)):
        open_days = [d for d in days if d != rest_day and room_on(d) and not _has(drafts, d, draft.modality)]
        if open_days:
            day = min(
                open_days,
                key=lambda d: (
                    load[d],
                    1 - near.get(d, 1),
                    d in hard_days,
                    sum(x.minutes for x in drafts if x.day == d),
                    d,
                ),
            )
            draft.day = day
            if day in near:
                info = rules.modality(draft.modality)
                short = max(near[day] * info["typical"], info["min"] * sess["shortest_scale"])
                draft.minutes = min(draft.minutes, _round(short, sess, _NO_LIMIT))
            load[day] += 1
            drafts.append(draft)
            continue
        # No day left: lengthen sessions of the same means as far as their limits allow
        absorb(draft.modality, draft.minutes, [x for x in drafts if x.day not in near])

    if brick is not None and brick.day is None and not place_brick():
        # No ride with room next to it: an ordinary short run on the emptiest day
        open_days = [d for d in days if d not in near and room_on(d) and not _has(drafts, d, Modality.RUN)]
        if open_days:
            brick.day = min(open_days, key=lambda d: (d == rest_day, load[d], d))
            load[brick.day] += 1
            drafts.append(brick)

    # ---- strength ----
    strength_days: list[int] = []
    allowed = [d for d in days if (race_weekday is None or d != race_weekday - 1) and d not in near]
    # In a week with a race near, half of the ordinary days is enough for it
    for _ in range(min(frame.strength_sessions, (len(allowed) + 1) // 2) if raced else frame.strength_sessions):
        free = [d for d in allowed if d not in strength_days]
        if not free:
            break
        strength_days.append(
            min(
                free,
                key=lambda d: (
                    any(abs(d - s) < 2 for s in strength_days),
                    d not in hard_days,
                    d == long_day - 1,
                    d == rest_day,
                    d,
                ),
            )
        )
    for day in strength_days:
        drafts.append(
            _Draft(Modality.STRENGTH, Kind.STRENGTH, rules["strength"]["minutes"], day=day, why=["strength_sessions"])
        )

    _tag_downhill([x for x in drafts if x.day not in near], frame, rules)
    # Less got into the week than planned: the hard work shrinks with it, so that the week does not become harder
    placed = sum(x.minutes for x in drafts if x.day is not None and x.kind is not Kind.STRENGTH)
    hard_sessions = sorted((x for x in drafts if x.hard), key=lambda x: -x.work)
    work = sum(x.work for x in hard_sessions)
    allowed = placed * (frame.tid.mid + frame.tid.high) + sess["round_to"]
    if work > allowed:
        share = allowed / work
        for x in hard_sessions:
            reps = max(1, math.floor(x.reps * share))
            lacking[x.kind] += (x.reps - reps) * x.rep_minutes
            x.reps, x.work = reps, float(reps * x.rep_minutes)
    if frame.focus is None and not raced:
        # A focus or a race means fewer hard sessions on purpose
        notes += [f"hard_short:{kind.value}:{round(lack)}" for kind, lack in lacking.items() if lack >= 2]

    # What a means was given and did not get into sessions: the days or a limit had no room for it
    for modality, minutes in granted.items():
        missing = minutes - sum(x.minutes for x in drafts if x.modality is modality and x.day is not None)
        if missing >= 2 * sess["round_to"] and not raced:
            notes.append(f"left_out:{modality.value}:{round(missing)}")

    sessions = [_finish(x, frame, allocation, profile, rules, raced) for x in drafts if x.day is not None]
    sessions += race_sessions
    sessions.sort(key=lambda s: (s.day, not s.hard, s.kind is Kind.STRENGTH, s.modality.value))
    return WeekPlan(frame=frame, sessions=tuple(sessions), notes=tuple(notes))


def _pick_hard_days(candidates: list[int], long_day: int, count: int, sessions: int, per_day: int) -> list[int]:
    """Up to `count` days that are never next to each other.

    The day of the long session stays free of hard work as long as the hard sessions fit on the
    other days. Among the choices: not the day before the long session, and as far apart as possible.
    """

    def best(pool: list[int], size: int) -> list[int]:
        valid = [c for c in combinations(pool, size) if all(b - a > 1 for a, b in zip(c, c[1:], strict=False))]
        if not valid:
            return []
        gap = lambda c: min((b - a for a, b in zip(c, c[1:], strict=False)), default=7)  # noqa: E731
        return list(max(valid, key=lambda c: (long_day - 1 not in c, gap(c), [-d for d in c])))

    calm = [d for d in candidates if d != long_day]
    sessions = min(sessions, count * per_day)
    for size in range(min(count, len(calm)), 0, -1):
        chosen = best(calm, size)
        if chosen and size * per_day >= sessions:
            return chosen
    for size in range(min(count, len(candidates)), 0, -1):
        chosen = best(candidates, size)
        if chosen:
            return chosen
    return []


def _weighted_turns(weights: dict[Discipline, float], count: int, offset: int) -> list[Discipline]:
    """Whose turn it is, `count` times, in proportion to the weights and evenly spread.

    The offset moves the start from week to week, so that every discipline gets its hard sessions
    over time even when a week has only one or two.
    """
    total = sum(weights.values())
    credit = dict.fromkeys(weights, 0.0)
    turns = []
    for _ in range(offset + count):
        for discipline, weight in weights.items():
            credit[discipline] += weight
        best = max(credit, key=lambda d: credit[d])
        credit[best] -= total
        turns.append(best)
    return turns[offset:]


def _length(draft: _Draft, work: float, scale: float, rules: Rules) -> float:
    """Minutes a hard session needs for this much work: warm-up, work, pauses, cool-down."""
    sess = rules["sessions"]
    info = rules.modality(draft.modality)
    high = draft.kind is Kind.INTERVALS
    work = min(work, sess["max_high_work" if high else "max_mid_work"])
    pause = sess["high_recovery_ratio" if high else "mid_recovery_ratio"]
    return (info["warmup"] + info["cooldown"]) * scale + work * (1 + pause)


def _size(draft: _Draft, work: float, room: float, scale: float, rules: Rules) -> bool:
    """Give a hard session this much work, or as much as `room` minutes and the rules allow.

    Sets work, repetitions and length. False, with the draft unchanged, if that would be too little.
    """
    sess = rules["sessions"]
    info = rules.modality(draft.modality)
    high = draft.kind is Kind.INTERVALS
    pause = sess["high_recovery_ratio" if high else "mid_recovery_ratio"]
    around = (info["warmup"] + info["cooldown"]) * scale
    room = math.floor(min(room, _NO_LIMIT))
    work = min(work, sess["max_high_work" if high else "max_mid_work"], (room - around) / (1 + pause))
    if work < sess["min_high_work" if high else "min_mid_work"] * scale:
        return False
    rep = sess["high_rep_minutes" if high else "mid_rep_minutes"]
    shortest, longest = sess["high_rep_range" if high else "mid_rep_range"]
    # Repetitions of the usual length if that misses the work by a minute at most, else the closest other length
    shapes = [(n, length) for length in range(shortest, longest + 1) for n in range(1, int((work + 1) // length) + 1)]
    reps, rep_minutes = min(
        shapes, key=lambda shape: (max(0.0, abs(work - shape[0] * shape[1]) - 1), abs(shape[1] - rep), -shape[1])
    )
    draft.reps, draft.rep_minutes, draft.work = reps, rep_minutes, float(reps * rep_minutes)
    draft.minutes = max(draft.work, min(room, _round(around + draft.work * (1 + pause), sess, _NO_LIMIT)))
    return True


def _limit(draft: _Draft, upper) -> float:
    """How long this session may become when left-over minutes are added to it."""
    return upper(draft.modality, "long_cap" if draft.kind is Kind.LONG else "easy_max")


_FAMILIES = (RUN_LIKE, frozenset({Modality.XC_CLASSIC, Modality.XC_SKATE}))


def _has(drafts: list[_Draft], day: int, modality: Modality) -> bool:
    """Whether the day already has this sport or its sibling: no two runs and no two ski sessions on one day."""
    family = next((f for f in _FAMILIES if modality in f), frozenset({modality}))
    return any(x.day == day and x.modality in family for x in drafts)


def _round(minutes: float, sess: dict, limit: float) -> int:
    step = sess["round_to"]
    return int(min(step * round(minutes / step), math.floor(limit)))


def _tag_downhill(drafts: list[_Draft], frame: WeekFrame, rules: Rules) -> None:
    if frame.phase.value not in rules["trail"]["downhill_phases"] or frame.race_day is not None:
        return
    trails = sorted(
        (x for x in drafts if x.modality is Modality.TRAIL and not x.hard),
        key=lambda x: (x.kind is not Kind.LONG, -x.minutes),
    )
    if trails:
        trails[0].tags.append("downhill")
        trails[0].why.append("trail_downhill")


def _finish(
    draft: _Draft,
    frame: WeekFrame,
    allocation: dict[Discipline, dict[Modality, float]],
    profile: Profile,
    rules: Rules,
    raced: RaceWeek,
) -> Session:
    why = list(draft.why)
    zones = Zones()
    if draft.kind is not Kind.STRENGTH:
        minutes = int(draft.minutes)
        if draft.hard:
            focus = [rules["focus"][frame.focus.value]["rule"]] if frame.focus else []
            why += ["hard_days", *(focus or ["tid_presets"]), "session_shape"]
            if frame.phase in (Phase.SPECIFIC, Phase.TAPER):
                why.append("tid_phase_shift")
            work = float(draft.work)
            zones = (
                Zones(low=minutes - work, high=work)
                if draft.kind is Kind.INTERVALS
                else Zones(low=minutes - work, mid=work)
            )
        else:
            why.append("tid_mostly_low")
            zones = Zones(low=minutes)
        if draft.modality in RUN_LIKE:
            why.append("run_single_session_spike")
        discipline = draft.discipline
        if discipline is not None and rules.transfer_class(discipline, draft.modality) != "specific":
            if f"specific_unavailable:{discipline.value}" in frame.notes:
                why.append("transfer_specific_unavailable")
            else:
                why += ["transfer_classes", "transfer_caps"]
        if draft.modality is Modality.SWIM and len(allocation) > 1:
            why.append("transfer_swim_specific")
        run_parts = [by for d, by in allocation.items() if d in (Discipline.RUN, Discipline.TRAIL)]
        if draft.modality in RUN_LIKE and any(m not in RUN_LIKE for by in run_parts for m in by):
            why.append("run_continuity")
        if frame.phase is Phase.TAPER:
            why.append("taper_volume")
        if frame.recovery:
            why.append("progression_recovery_week")
        if draft.day in raced.before:
            why.append(rules["side_races"]["rule"])
        if draft.day in raced.after:
            why.append(rules["side_races"]["recovery_rule"])
    day = frame.start + timedelta(days=draft.day or 0)
    return Session(
        day=day,
        modality=draft.modality,
        kind=draft.kind,
        minutes=int(draft.minutes),
        zones=zones,
        discipline=draft.discipline,
        reps=draft.reps,
        rep_minutes=draft.rep_minutes,
        tags=tuple(draft.tags),
        why=tuple(dict.fromkeys(why)),
        indoor=draft.modality is Modality.BIKE and day.month in profile.indoor_months,
    )
