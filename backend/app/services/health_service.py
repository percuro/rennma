"""Illness, injury, period and vacation of one person: entered by them, sealed, and read only for them.

What an entry says is never stored in the clear (app/models/health.py), so nothing here can be asked
of the database; a person has few of them, and all are read at once. Nothing is concluded: rennma
never takes somebody for ill, and never goes from a part of the body to a sport.

What follows from an entry is the rule book's business (app/services/planning: illness.py, injury.py,
cycle.py, vacation.py); this hands it the entries.
"""

import json
import logging
from collections.abc import Iterable
from datetime import date, datetime, timedelta

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models.health import HealthEntry
from app.models.plan import TrainingProfile
from app.schemas.entries import (
    EntryRead,
    EntryWrite,
    HealthRead,
    IllnessWrite,
    InjuryWrite,
    PeriodWrite,
    SportLimitEntry,
    VacationWrite,
)
from app.services import planning, secret_box
from app.services.effort import most_done, trained
from app.services.plan_blocks import rules
from app.services.planning import Allowed, Modality

logger = logging.getLogger(__name__)

ILLNESS, INJURY, PERIOD, VACATION = "illness", "injury", "period", "vacation"
_SETTINGS = "settings"
# Nobody remembers further back, and nothing is compared with it
OLDEST_DAYS = 400
# Two periods never begin so close to each other: one of them is a slip
CLOSE_DAYS = 10
# How far ahead a vacation can be entered
AHEAD_DAYS = 400
# What anybody can enter an injury for, without a profile
_COMMON = (Modality.RUN, Modality.BIKE, Modality.SWIM, Modality.STRENGTH)


def _day(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


class HealthService:
    def __init__(self, db: Session, user_id: int, today: date, now: datetime):
        self.db = db
        self.user_id = user_id
        self.today = today
        self.now = now
        self._known: list[tuple[HealthEntry, dict]] | None = None
        self.unreadable = 0

    # --- The sealed entries ---------------------------------------------------

    def _all(self) -> list[tuple[HealthEntry, dict]]:
        if self._known is None:
            self._known, self.unreadable = [], 0
            rows = self.db.scalars(
                select(HealthEntry).where(HealthEntry.user_id == self.user_id).order_by(HealthEntry.id)
            )
            for row in rows:
                text = secret_box.unseal(row.sealed)
                if text is None:
                    self.unreadable += 1
                else:
                    self._known.append((row, json.loads(text)))
            if self.unreadable:
                logger.warning("%d entries of account %s cannot be read", self.unreadable, self.user_id)
        return self._known

    def _of(self, kind: str) -> list[tuple[HealthEntry, dict]]:
        return [(row, data) for row, data in self._all() if data["kind"] == kind]

    def _get(self, entry_id: int, kind: str | None = None) -> tuple[HealthEntry, dict]:
        for row, data in self._all():
            if row.id == entry_id and data["kind"] != _SETTINGS and kind in (None, data["kind"]):
                return row, data
        raise AppError(status.HTTP_404_NOT_FOUND, "entry_not_found", "Entry not found")

    def _add(self, data: dict) -> None:
        self.db.add(HealthEntry(user_id=self.user_id, sealed=secret_box.seal(json.dumps(data)), created_at=self.now))
        self._known = None

    def _store(self, row: HealthEntry, data: dict) -> None:
        row.sealed = secret_box.seal(json.dumps(data))
        self._known = None

    def exported(self) -> list[dict]:
        """In the clear, for the person's own export."""
        return [data for _, data in self._all()]

    # --- For the rules --------------------------------------------------------

    def illnesses(self) -> list[planning.Illness]:
        return [_illness(data) for _, data in self._of(ILLNESS)]

    def limits(self) -> list[planning.SportLimit]:
        return [limit for _, data in self._of(INJURY) for limit in _limits(data)]

    def vacations(self) -> list[planning.Vacation]:
        return [_vacation(data) for _, data in self._of(VACATION)]

    def on_vacation(self, day: date) -> bool:
        return any(vacation.on(day) for vacation in self.vacations())

    def sports_on(self, day: date) -> dict[Modality, planning.SportToday]:
        """What an injury limits on that day, and what a vacation leaves out."""
        return planning.with_vacations(self.limits_on(day), self.vacations(), day)

    def limits_on(self, day: date) -> dict[Modality, planning.SportToday]:
        """Only what an injury limits."""
        return planning.sports_today(self.limits(), day, rules())

    def illness_on(self, day: date) -> planning.IllnessToday:
        return planning.illness_today(self.illnesses(), day, rules())

    def sick(self, day: date) -> bool:
        return any(illness.on(day) for illness in self.illnesses())

    @property
    def cycle(self) -> bool:
        return any(data["cycle"] for _, data in self._of(_SETTINGS))

    def period_starts(self) -> list[date]:
        """Empty while the cycle is switched off, whatever was entered before."""
        return sorted(date.fromisoformat(data["start"]) for _, data in self._of(PERIOD)) if self.cycle else []

    def sports(self) -> list[Modality]:
        """What an injury can be entered for: the sports of the profile, else the common ones and those done lately."""
        means = self.db.scalar(select(TrainingProfile.means).where(TrainingProfile.user_id == self.user_id))
        if means:
            return [Modality(entry["modality"]) for entry in means]
        lately = trained(self.db, self.user_id, self.today - timedelta(weeks=4), self.today)
        return [m for m in dict.fromkeys((*_COMMON, *most_done(lately))) if m is not Modality.OTHER]

    # --- Reading --------------------------------------------------------------

    def read(self) -> HealthRead:
        shown = [(row, data) for row, data in self._all() if data["kind"] in (ILLNESS, INJURY, VACATION)]
        if self.cycle:
            shown += self._of(PERIOD)
        entries = [self._entry_read(row, data) for row, data in shown]
        entries.sort(key=lambda e: (e.running, e.start, e.id), reverse=True)
        return HealthRead(cycle=self.cycle, entries=entries, sports=self.sports(), unreadable=self.unreadable)

    def _entry_read(self, row: HealthEntry, data: dict) -> EntryRead:
        start, well_on, end = date.fromisoformat(data["start"]), _day(data.get("well_on")), _day(data.get("end"))
        last = well_on - timedelta(days=1) if well_on else end or self.today
        vacation = data["kind"] == VACATION
        running = start <= self.today <= end if vacation else data["kind"] != PERIOD and well_on is None
        return EntryRead(
            id=row.id,
            kind=data["kind"],
            start=start,
            well_on=well_on,
            end=end,
            running=running,
            days=max(0, ((last if vacation else min(last, self.today)) - start).days + 1),
            severity=data.get("severity"),
            body_part=data.get("body_part"),
            sports=[
                SportLimitEntry(modality=modality, level="free" if sport["free_on"] else sport["level"])
                for modality, sport in data.get("sports", {}).items()
            ],
            possible=data.get("possible", []),
        )

    def next_vacation(self) -> EntryRead | None:
        """The vacation that begins next."""
        ahead = [entry for entry in self.read().entries if entry.kind == VACATION and entry.start > self.today]
        return min(ahead, key=lambda entry: entry.start, default=None)

    # --- Entering -------------------------------------------------------------

    def _check_days(self, start: date, end: date | None) -> None:
        if not self.today - timedelta(days=OLDEST_DAYS) <= start <= self.today:
            raise AppError(
                status.HTTP_422_UNPROCESSABLE_CONTENT, "entry_day_out_of_range", "Only the last year, not the future"
            )
        if end is not None and not start <= end <= self.today:
            raise AppError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "entry_ends_too_early",
                "The end lies between the start and today",
            )

    def write(self, data: EntryWrite, entry_id: int | None = None) -> None:
        """Enter something, or change what was entered."""
        row, before = self._get(entry_id, data.kind) if entry_id is not None else (None, {})
        if not isinstance(data, VacationWrite):
            self._check_days(data.start, data.end if isinstance(data, PeriodWrite) else data.well_on)
        if isinstance(data, VacationWrite):
            new = self._vacation_data(data, entry_id)
        elif isinstance(data, PeriodWrite):
            new = self._period(data, entry_id)
        elif isinstance(data, IllnessWrite):
            new = self._illness_data(data, entry_id, before)
        else:
            new = self._injury_data(data, before)
        if row is None:
            self._add(new)
        else:
            self._store(row, new)
        self.db.commit()

    def _period(self, data: PeriodWrite, entry_id: int | None) -> dict:
        others = [date.fromisoformat(other["start"]) for row, other in self._of(PERIOD) if row.id != entry_id]
        if any(abs((start - data.start).days) < CLOSE_DAYS for start in others):
            raise AppError(status.HTTP_409_CONFLICT, "period_too_close", "There is one entered within ten days")
        return {
            "kind": PERIOD,
            "start": data.start.isoformat(),
            "end": data.end.isoformat() if data.end else None,
        }

    def _vacation_data(self, data: VacationWrite, entry_id: int | None) -> dict:
        first, last = self.today - timedelta(days=OLDEST_DAYS), self.today + timedelta(days=AHEAD_DAYS)
        if not first <= data.start <= last or data.end > last:
            raise AppError(
                status.HTTP_422_UNPROCESSABLE_CONTENT, "vacation_out_of_range", "Only the last year and the next one"
            )
        if data.end < data.start:
            raise AppError(
                status.HTTP_422_UNPROCESSABLE_CONTENT, "vacation_ends_too_early", "The end lies before the start"
            )
        others = [_vacation(other) for row, other in self._of(VACATION) if row.id != entry_id]
        if any(other.start <= data.end and data.start <= other.end for other in others):
            raise AppError(status.HTTP_409_CONFLICT, "vacation_overlaps", "There is a vacation on these days already")
        return {
            "kind": VACATION,
            "start": data.start.isoformat(),
            "end": data.end.isoformat(),
            "possible": list(dict.fromkeys(data.possible)),
        }

    def _illness_data(self, data: IllnessWrite, entry_id: int | None, before: dict) -> dict:
        if data.well_on is None and any(
            other["well_on"] is None for row, other in self._of(ILLNESS) if row.id != entry_id
        ):
            raise AppError(status.HTTP_409_CONFLICT, "already_ill", "One illness at a time")
        return {
            "kind": ILLNESS,
            "start": data.start.isoformat(),
            "well_on": data.well_on.isoformat() if data.well_on else None,
            "severity": data.severity,
            # Saying something about it answers the question of the day
            "asked_on": self.today.isoformat(),
            "replanned": before.get("replanned", False),
        }

    def _injury_data(self, data: InjuryWrite, before: dict) -> dict:
        today, start = self.today.isoformat(), data.start.isoformat()
        sports: dict[str, dict] = {name: dict(sport) for name, sport in before.get("sports", {}).items()}
        for sport in sports.values():
            if sport["since"] == before["start"]:
                sport["since"] = start
        for entry in data.sports:
            known = sports.get(entry.modality)
            if entry.level == Allowed.FREE:
                if known is not None and before["entered"] == today:
                    # A slip, put right on the same day
                    del sports[entry.modality]
                elif known is not None:
                    # It stays with the entry: from today on the way back in stages begins
                    known["free_on"] = known["free_on"] or today
            elif known is None:
                sports[entry.modality] = {"level": entry.level, "since": today if before else start, "free_on": None}
            else:
                if known["free_on"]:
                    known["since"] = today
                known["level"], known["free_on"] = entry.level, None
        if not sports or (data.well_on is None and all(sport["free_on"] for sport in sports.values())):
            raise AppError(
                status.HTTP_422_UNPROCESSABLE_CONTENT, "injury_without_limit", "At least one sport is limited"
            )
        return {
            "kind": INJURY,
            "start": start,
            "well_on": data.well_on.isoformat() if data.well_on else None,
            "body_part": data.body_part,
            "sports": sports,
            "entered": before.get("entered", today),
            "pain": before.get("pain", []),
            "asked_on": today,
        }

    def delete(self, entry_id: int) -> str:
        """As if it had never been entered. Returns what kind it was."""
        row, data = self._get(entry_id)
        self.db.delete(row)
        self.db.commit()
        self._known = None
        return data["kind"]

    def set_cycle(self, on: bool) -> None:
        """Switched off, the periods entered stay stored and are neither shown nor used."""
        settings = self._of(_SETTINGS)
        if settings:
            self._store(settings[0][0], {"kind": _SETTINGS, "cycle": on})
        elif on:
            self._add({"kind": _SETTINGS, "cycle": True})
        self.db.commit()

    # --- What is asked --------------------------------------------------------

    def ask_illness(self) -> int | None:
        """The illness to ask about today: "Still ill?", once a day."""
        for row, data in self._of(ILLNESS):
            if data["well_on"] is None and date.fromisoformat(data["asked_on"]) < self.today:
                return row.id
        return None

    def ask_injury(self) -> int | None:
        """The injury to ask about: whether anything changed, once a week."""
        latest = self.today - timedelta(days=rules()["injury"]["ask_days"])
        for row, data in self._of(INJURY):
            if data["well_on"] is None and date.fromisoformat(data["asked_on"]) <= latest:
                return row.id
        return None

    def unchanged(self, entry_id: int) -> None:
        """The answer "still the same"."""
        row, data = self._get(entry_id)
        if data["kind"] not in (ILLNESS, INJURY):
            raise AppError(status.HTTP_404_NOT_FOUND, "entry_not_found", "Entry not found")
        self._store(row, {**data, "asked_on": self.today.isoformat()})
        self.db.commit()

    def ask_replan(self) -> int | None:
        """An illness that was long and is over, for which the plan was not made anew yet."""
        book = rules()
        for row, data in self._of(ILLNESS):
            illness = _illness(data)
            until = illness.easy_until(book)
            if until is None or data.get("replanned") or not illness.well_on <= self.today <= until:
                continue
            if illness.days(self.today) >= book["illness"]["replan_days"]:
                return row.id
        return None

    def replanned(self, entry_id: int) -> None:
        row, data = self._get(entry_id, ILLNESS)
        self._store(row, {**data, "replanned": True})
        self.db.commit()

    def _gentle(self, data: dict, modality: Modality) -> bool:
        """Whether this injury lets the sport be done, but only easily, today."""
        limits = [limit for limit in _limits(data) if limit.modality is modality]
        found = planning.sports_today(limits, self.today, rules()).get(modality)
        return found is not None and found.level is Allowed.EASY

    def ask_pain(self, done: Iterable[Modality]) -> tuple[int, Modality] | None:
        """The injury and the sport to ask about, of those that were done today."""
        for modality in dict.fromkeys(done):
            for row, data in self._of(INJURY):
                if self._gentle(data, modality) and self._pain_today(data, modality) is None:
                    return row.id, modality
        return None

    def _pain_today(self, data: dict, modality: Modality) -> dict | None:
        today = self.today.isoformat()
        return next((p for p in data["pain"] if (p["day"], p["sport"]) == (today, modality.value)), None)

    def set_pain(self, entry_id: int, modality: Modality, pain: str) -> None:
        row, data = self._get(entry_id, INJURY)
        if modality.value not in data["sports"]:
            raise AppError(status.HTTP_404_NOT_FOUND, "entry_not_found", "Entry not found")
        today = self.today.isoformat()
        others = [p for p in data["pain"] if (p["day"], p["sport"]) != (today, modality.value)]
        said = {"day": today, "sport": modality.value, "pain": pain, "settled": pain != "clear"}
        self._store(row, {**data, "pain": [*others, said]})
        self.db.commit()

    def ask_block(self) -> tuple[int, Modality] | None:
        """After clear pain today: whether the sport is out of the question again."""
        for row, data in self._of(INJURY):
            for name in data["sports"]:
                said = self._pain_today(data, Modality(name))
                if said is not None and not said["settled"] and self._gentle(data, Modality(name)):
                    return row.id, Modality(name)
        return None

    def block(self, entry_id: int, modality: Modality, block: bool) -> None:
        row, data = self._get(entry_id, INJURY)
        said = self._pain_today(data, modality)
        if modality.value not in data["sports"] or said is None:
            raise AppError(status.HTTP_404_NOT_FOUND, "entry_not_found", "Entry not found")
        said["settled"] = True
        if block:
            today = self.today.isoformat()
            if data["well_on"] is not None:
                # It is back; the other sports go on with their way back
                for sport in data["sports"].values():
                    sport["free_on"] = sport["free_on"] or data["well_on"]
                data["well_on"] = None
            sport = data["sports"][modality.value]
            if sport["free_on"]:
                sport["since"] = today
            sport["level"], sport["free_on"] = Allowed.NO.value, None
            data["asked_on"] = today
        self._store(row, data)
        self.db.commit()

    def see_doctor(self) -> bool:
        """An illness, or an injury, that has lasted for so long that somebody should look at it."""
        if self.illness_on(self.today).see_doctor:
            return True
        latest = (self.today - timedelta(days=rules()["injury"]["doctor_days"])).isoformat()
        return any(data["well_on"] is None and data["start"] <= latest for _, data in self._of(INJURY))


def _illness(data: dict) -> planning.Illness:
    return planning.Illness(
        date.fromisoformat(data["start"]), planning.Severity(data["severity"]), _day(data["well_on"])
    )


def _vacation(data: dict) -> planning.Vacation:
    return planning.Vacation(
        date.fromisoformat(data["start"]),
        date.fromisoformat(data["end"]),
        frozenset(Modality(name) for name in data["possible"]),
    )


def _limits(data: dict) -> list[planning.SportLimit]:
    well_on, out = _day(data["well_on"]), []
    for name, sport in data["sports"].items():
        since = date.fromisoformat(sport["since"])
        ends = [day for day in (_day(sport["free_on"]), well_on) if day is not None]
        clear = [date.fromisoformat(p["day"]) for p in data["pain"] if p["sport"] == name and p["pain"] == "clear"]
        out.append(
            planning.SportLimit(
                modality=Modality(name),
                level=Allowed(sport["level"]),
                since=since,
                # Free again before the limit began: both on one day
                free_on=max(min(ends), since) if ends else None,
                clear_pain=tuple(clear),
            )
        )
    return out
