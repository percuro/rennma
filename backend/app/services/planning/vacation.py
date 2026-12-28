"""A vacation: the days on which only some sports, or none, can be done.

It is no limit of the body. What an injury allows stays as it is beside it, a race stays where it is,
and nothing that falls out is made up for.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import date

from .injury import FREE, SportToday
from .model import Modality


@dataclass(frozen=True)
class Vacation:
    """From start up to and with end. possible: the sports that can be done there; empty: training pauses."""

    start: date
    end: date
    possible: frozenset[Modality] = frozenset()

    def on(self, day: date) -> bool:
        return self.start <= day <= self.end


def with_vacations(
    sports: Mapping[Modality, SportToday], vacations: Iterable[Vacation], day: date
) -> dict[Modality, SportToday]:
    """The limits of that day, and with them the sports that cannot be done where the athlete is."""
    out = dict(sports)
    for vacation in vacations:
        if vacation.on(day):
            for modality in Modality:
                if modality is not Modality.OTHER and modality not in vacation.possible:
                    out[modality] = replace(out.get(modality, FREE), away=True)
    return out
