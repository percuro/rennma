"""Seasons made up from a seed: goals, days, hours and means in combinations nobody thought of."""

from __future__ import annotations

import random
from datetime import date, timedelta

from app.services.planning import Goal, History, Means, Modality, Profile, Rules
from tests.planning_examples import Example

_EXTRA = [Modality.RUN, Modality.TRAIL, Modality.BIKE, Modality.SWIM, Modality.XC_CLASSIC, Modality.XC_SKATE]
_SEASONS = [None, frozenset({12, 1, 2, 3}), frozenset({4, 5, 6, 7, 8, 9, 10}), frozenset({11, 12, 1, 2})]


def random_examples(rules: Rules, count: int, seed: int) -> list[Example]:
    rng = random.Random(seed)
    formats = [(sport, key) for sport, keys in rules.sports().items() for key in keys]
    out = []
    for number in range(count):
        sport, key = rng.choice(formats)
        fmt = rules.format(sport, key)
        days = tuple(sorted(rng.sample(range(7), rng.randint(2, 7))))
        now = round(rng.uniform(2.0, 10.0), 1)
        peak = round(now + rng.uniform(0.0, 6.0), 1)

        means: list[Means] = []
        for discipline in fmt.weights:
            own = rules.specific(discipline)
            # The main means of each discipline, sometimes only for part of the year; sometimes the second as well
            means.append(Means(own[0], months=rng.choice(_SEASONS) if rng.random() < 0.25 else None))
            if len(own) > 1 and rng.random() < 0.5:
                means.append(Means(own[1], max_sessions=rng.choice([None, 1, 2])))
        for modality in rng.sample(_EXTRA, rng.randint(0, 3)):
            if modality not in {m.modality for m in means}:
                means.append(
                    Means(
                        modality,
                        months=rng.choice(_SEASONS),
                        min_sessions=rng.choice([0, 0, 1]),
                        max_sessions=rng.choice([None, None, 1, 2]),
                    )
                )
        if rng.random() < 0.6:
            means.append(Means(Modality.STRENGTH))
        rng.shuffle(means)

        start = date(2026, 1, 5) + timedelta(days=rng.randint(0, 700))
        goal_day = start + timedelta(days=rng.randint(10, 300))
        history = History(
            longest_run_min_30d=rng.choice([None, 20, 35, 50, 75, 110]),
            recent_week_hours=rng.choice([(), (now,), (now * 0.6, now * 0.8, now)]),
        )
        out.append(
            Example(
                title=f"random {number}: {sport}/{key}",
                goal=Goal(sport, key, goal_day),
                profile=Profile(
                    hours_now=now, hours_peak=peak, days=days, long_day=rng.choice(days), means=tuple(means)
                ),
                start=start,
                history=history,
            )
        )
    return out
