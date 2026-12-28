"""The challenge of a day: three to choose from, one or none, and whether it was done.

No streaks and no points: what somebody wants to follow every day is a habit, and there is an app for
that. The three are the same all day, however often the page is opened.
"""

from collections.abc import Mapping
from datetime import date, datetime, timedelta
from hashlib import sha256
from statistics import fmean

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models.challenge import DayChallenge, OwnChallenge
from app.models.daily import DailyValues
from app.schemas.balance import (
    ChallengeRead,
    ChallengesRead,
    ChallengeToday,
    OwnChallengeRead,
    OwnChallengeWrite,
    ReadyChallenge,
)
from app.services import challenges, day_settings
from app.services.challenges import BY_KEY, EVERYDAY, FLOORS, READY, SLEEP, STEPS, TOPICS
from app.services.plan_blocks import rules

MOST_OWN = 50
_OWN = "own:"


def _times(times: int) -> int | None:
    """What is done once is ticked, not counted."""
    return times if times > 1 else None


class ChallengeService:
    def __init__(self, db: Session, user_id: int, today: date, now: datetime, lang: str):
        self.db = db
        self.user_id = user_id
        self.today = today
        self.now = now
        self.lang = lang

    # --- The choice of a day --------------------------------------------------

    def _chosen(self, day: date) -> DayChallenge | None:
        return self.db.scalar(select(DayChallenge).where(DayChallenge.user_id == self.user_id, DayChallenge.day == day))

    def _order(self, key: str) -> bytes:
        return sha256(f"{self.user_id}|{self.today}|{key}".encode()).digest()

    def _targets(self, days: Mapping[date, DailyValues]) -> dict[str, int]:
        """What the measured ones aim at: a little more than usual. Without enough days they are not offered."""
        book, since = rules()["challenges"], self.today - timedelta(days=rules()["today"]["hrv_baseline_days"])
        past = [row for day, row in days.items() if since <= day < self.today]

        def usual(name: str) -> float | None:
            values = [value for row in past if (value := getattr(row, name)) is not None]
            return fmean(values) if len(values) >= book["min_days"] else None

        out = {}
        if (steps := usual("steps")) is not None:
            step = book["steps_round"]
            out[STEPS] = max(step * round(steps * book["steps_factor"] / step), book["steps_least"])
        if (floors := usual("floors")) is not None:
            out[FLOORS] = round(floors) + book["floors_more"]
        if usual("sleep_seconds") is not None:
            out[SLEEP] = round(book["sleep_hours"] * 3600)
        return out

    def _offers(self, days: Mapping[date, DailyValues], gentle: bool) -> list[ChallengeRead]:
        """gentle: a day of bad form, an illness or an injury; then nothing asks for more movement."""
        off, targets = set(self._off()), self._targets(days)
        pool = [
            ChallengeRead(
                key=ready.key,
                text=challenges.text_of(ready.key, targets.get(ready.key), self.lang),
                topic=ready.topic,
                measure=ready.measure,
                target=_times(ready.times) if ready.measure is None else targets.get(ready.key),
                value=None,
                done=None,
            )
            for ready in READY
            if ready.key not in off and (ready.measure is None or ready.key in targets)
        ]
        pool += [
            ChallengeRead(
                key=f"{_OWN}{own.id}",
                text=own.text,
                topic=own.topic,
                measure=None,
                target=_times(own.times),
                value=None,
                done=None,
            )
            for own in self._own()
        ]
        pool = sorted((c for c in pool if not (gentle and c.topic == EVERYDAY)), key=lambda c: self._order(c.key))
        # One of every topic first, then whatever comes next
        first = [next((c for c in pool if c.topic == topic), None) for topic in TOPICS]
        chosen = [c for c in first if c is not None]
        chosen += [c for c in pool if c not in chosen]
        chosen = chosen[: rules()["challenges"]["offered"]]
        return sorted(chosen, key=lambda c: TOPICS.index(c.topic))

    def _read_chosen(self, row: DayChallenge, days: Mapping[date, DailyValues]) -> ChallengeRead:
        value, done = None, row.done
        if row.measure is not None:
            on = row.day + timedelta(days=1) if row.measure == SLEEP else row.day
            known = days.get(on)
            value = getattr(known, "sleep_seconds" if row.measure == SLEEP else row.measure) if known else None
            reached = value is not None and row.target is not None and value >= row.target
            # A night is over once it is there; steps can still come until the end of the day
            still_open = value is None or (row.measure != SLEEP and on >= self.today)
            done = True if reached else None if still_open else False
        elif row.target is not None:
            value = row.count
        text = row.text if row.key not in BY_KEY else challenges.text_of(row.key, row.target, self.lang)
        return ChallengeRead(
            key=row.key,
            text=text or "",
            topic=row.topic,
            measure=row.measure,
            target=row.target,
            value=value,
            done=done,
        )

    def today_read(self, days: Mapping[date, DailyValues], gentle: bool, evening: bool = False) -> ChallengeToday:
        """evening: the day is nearly over, so nothing new is offered for it."""
        row, before = self._chosen(self.today), self._chosen(self.today - timedelta(days=1))
        last_night = before is not None and before.key is not None and before.measure == SLEEP
        return ChallengeToday(
            offers=self._offers(days, gentle) if row is None and not evening else [],
            chosen=self._read_chosen(row, days) if row is not None and row.key is not None else None,
            declined=row is not None and row.key is None,
            yesterday=self._read_chosen(before, days) if last_night else None,
        )

    def choose(self, key: str | None, days: Mapping[date, DailyValues], gentle: bool) -> None:
        """One of the three, or none today."""
        found = next((offer for offer in self._offers(days, gentle) if offer.key == key), None)
        if key is not None and found is None:
            raise AppError(status.HTTP_409_CONFLICT, "challenge_not_offered", "This one is not offered today")
        row = self._chosen(self.today)
        if row is None:
            row = DayChallenge(user_id=self.user_id, day=self.today, created_at=self.now)
            self.db.add(row)
        row.key, row.done, row.count = key, False, 0
        row.text = found.text if found is not None and key not in BY_KEY else None
        row.topic = found.topic if found is not None else None
        row.measure = found.measure if found is not None else None
        row.target = found.target if found is not None else None
        self.db.commit()

    def unchoose(self) -> None:
        """Back to the three."""
        row = self._chosen(self.today)
        if row is not None:
            self.db.delete(row)
            self.db.commit()

    def tick(self, done: bool) -> None:
        self._count(None if done else 0)

    def count(self, count: int) -> None:
        """How often it was done so far, for one that is to be done several times."""
        self._count(count)

    def _count(self, count: int | None) -> None:
        """None: as often as it takes. More than that is not counted: there are no points."""
        row = self._chosen(self.today)
        if row is None or row.key is None:
            raise AppError(status.HTTP_404_NOT_FOUND, "no_challenge", "No challenge was chosen today")
        if row.measure is not None:
            raise AppError(status.HTTP_409_CONFLICT, "challenge_measured", "Garmin decides about this one")
        times = row.target or 1
        row.count = times if count is None else min(count, times)
        row.done = row.count >= times
        self.db.commit()

    # --- Settings -------------------------------------------------------------

    def _off(self) -> list[str]:
        settings = day_settings.find(self.db, self.user_id)
        return settings.challenges_off if settings is not None else []

    def _own(self) -> list[OwnChallenge]:
        query = select(OwnChallenge).where(OwnChallenge.user_id == self.user_id).order_by(OwnChallenge.id)
        return list(self.db.scalars(query))

    def settings_read(self) -> ChallengesRead:
        off = set(self._off())
        return ChallengesRead(
            ready=[
                ReadyChallenge(
                    key=ready.key,
                    text=challenges.text_of(ready.key, None, self.lang),
                    topic=ready.topic,
                    measured=ready.measure is not None,
                    times=ready.times,
                    on=ready.key not in off,
                )
                for ready in READY
            ],
            own=[OwnChallengeRead.model_validate(own, from_attributes=True) for own in self._own()],
        )

    def switch(self, key: str, on: bool) -> None:
        if key not in BY_KEY:
            raise AppError(status.HTTP_404_NOT_FOUND, "challenge_not_found", "Challenge not found")
        settings = day_settings.find_or_add(self.db, self.user_id)
        off = set(settings.challenges_off) - {key} | (set() if on else {key})
        settings.challenges_off = [ready.key for ready in READY if ready.key in off]
        self.db.commit()

    def add(self, data: OwnChallengeWrite) -> None:
        text = " ".join(data.text.split())
        if not text:
            raise AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, "challenge_empty", "A challenge needs a text")
        count = self.db.scalar(select(func.count()).where(OwnChallenge.user_id == self.user_id))
        if count >= MOST_OWN:
            raise AppError(status.HTTP_409_CONFLICT, "too_many_challenges", "No more than fifty", most=MOST_OWN)
        own = OwnChallenge(user_id=self.user_id, text=text, topic=data.topic, times=data.times, created_at=self.now)
        self.db.add(own)
        self.db.commit()

    def remove(self, challenge_id: int) -> None:
        """What was chosen on a day keeps its text."""
        own = self.db.get(OwnChallenge, challenge_id)
        if own is None or own.user_id != self.user_id:
            raise AppError(status.HTTP_404_NOT_FOUND, "challenge_not_found", "Challenge not found")
        self.db.delete(own)
        self.db.commit()
