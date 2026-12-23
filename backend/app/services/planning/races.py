"""Side races: what a race on the way does to the days around it.

The race day belongs to the race. The days before it are shorter and never hard, the ones after it
too; how many depends on the distance. Everything else of the week stays as the frame wants it.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta

from .model import Discipline, Kind, Modality, Profile, Session, SideRace, Zones
from .rules import RaceDay, Rules


@dataclass(frozen=True)
class RaceWeek:
    """here: the races of this week. near: lighter weekdays with their share of an ordinary easy
    session, 0 for a free day; before and after say which side of a race they are on."""

    here: tuple[tuple[SideRace, RaceDay], ...] = ()
    near: Mapping[int, float] = field(default_factory=dict)
    before: frozenset[int] = frozenset()
    after: frozenset[int] = frozenset()

    def __bool__(self) -> bool:
        return bool(self.here or self.near)

    @property
    def days(self) -> set[int]:
        return {race.day.weekday() for race, _ in self.here}

    @property
    def minutes(self) -> int:
        return sum(minutes_of(race, info) for race, info in self.here)


def minutes_of(race: SideRace, info: RaceDay) -> int:
    return race.minutes or info.minutes


def around(start: date, races: Iterable[SideRace], rules: Rules) -> RaceWeek:
    """What the races, of this week and of the ones beside it, mean for the week from `start`."""
    here: list[tuple[SideRace, RaceDay]] = []
    near: dict[int, float] = {}
    sides: dict[str, set[int]] = {"before": set(), "after": set()}
    for race in sorted(races, key=lambda r: r.day):
        info = rules.side_race(race.sport, race.format)
        offset = (race.day - start).days
        if 0 <= offset < 7:
            here.append((race, info))
        shares = [("before", offset - len(info.before) + i, share) for i, share in enumerate(info.before)]
        shares += [("after", offset + 1 + i, share) for i, share in enumerate(info.after)]
        for side, day, share in shares:
            if 0 <= day < 7:
                near[day] = min(share, near.get(day, 1.0))
                sides[side].add(day)
    for race, _ in here:
        near.pop(race.day.weekday(), None)
    before, after = (frozenset(sides[side] & near.keys()) for side in ("before", "after"))
    return RaceWeek(tuple(here), near, before, after)


def make_room(
    allocation: Mapping[Discipline, Mapping[Modality, float]], days: Sequence[int], week: RaceWeek
) -> dict[Discipline, dict[Modality, float]]:
    """The minutes of the week beside its races.

    Every day has the same share of the week: the race takes the one of its day, a lighter day gives
    up part of its own.
    """
    every = set(days) | week.days
    share = sum(week.near.get(d, 1.0) for d in every - week.days) / len(every)
    out = {d: {m: v * share for m, v in by.items() if v * share >= 1} for d, by in allocation.items()}
    return {d: by for d, by in out.items() if by}


def sessions(week: RaceWeek, start: date, profile: Profile, rules: Rules) -> list[Session]:
    """The races themselves, as sessions."""
    out = []
    for race, info in week.here:
        disciplines = list(rules.format(race.sport, race.format).weights)
        modality, discipline = Modality.OTHER, None
        if len(disciplines) == 1:
            discipline = disciplines[0]
            own = rules.specific(discipline)
            means = [m.modality for m in profile.means if m.modality in own]
            modality = (means or own)[0]
        minutes = minutes_of(race, info)
        shares = info.zones
        out.append(
            Session(
                day=start + timedelta(days=race.day.weekday()),
                modality=modality,
                kind=Kind.RACE,
                minutes=minutes,
                zones=Zones(shares.low * minutes, shares.mid * minutes, shares.high * minutes),
                discipline=discipline,
                why=(rules["side_races"]["load_rule"], rules["side_races"]["recovery_rule"]),
                name=race.name,
            )
        )
    return out
