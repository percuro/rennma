"""Races on the way: the plan makes room for them and goes on.

Nothing here commits: that is the plan's business (services/plan_service.py).
"""

from datetime import date, datetime, timedelta

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models.plan import PlanRace, SeasonGoal
from app.schemas.plan import RaceRead, RaceWrite
from app.services import planning
from app.services.plan_blocks import rules

# How far away a race may be
MAX_DAYS = 730
MAX_AHEAD = 40
# No race reaches further than this into the days before or after it
REACH = timedelta(days=21)


class PlanRaces:
    def __init__(self, db: Session, user_id: int, today: date, now: datetime):
        self.db = db
        self.user_id = user_id
        self.today = today
        self.now = now

    def rows(self, start: date, end: date | None = None) -> list[PlanRace]:
        query = select(PlanRace).where(PlanRace.user_id == self.user_id, PlanRace.day >= start)
        if end is not None:
            query = query.where(PlanRace.day <= end)
        return list(self.db.scalars(query.order_by(PlanRace.day)))

    def on(self, day: date) -> PlanRace | None:
        return self.db.scalar(select(PlanRace).where(PlanRace.user_id == self.user_id, PlanRace.day == day))

    def around(self, start: date) -> tuple[planning.SideRace, ...]:
        """Those that can matter for the week from `start`."""
        rows = self.rows(start - REACH, start + REACH + timedelta(days=6))
        return tuple(planning.SideRace(row.sport, row.format, row.day, row.name, row.minutes) for row in rows)

    def get(self, race_id: int) -> PlanRace:
        row = self.db.get(PlanRace, race_id)
        # Somebody else's is as unknown as one that does not exist
        if row is None or row.user_id != self.user_id:
            raise AppError(status.HTTP_404_NOT_FOUND, "race_not_found", "Race not found")
        return row

    def _check(self, data: RaceWrite, row: PlanRace | None) -> None:
        if data.format not in rules().sports().get(data.sport, []):
            raise AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, "goal_unknown", "Unknown sport or format")
        if row is not None and row.day == data.day:
            return
        if not self.today <= data.day <= self.today + timedelta(days=MAX_DAYS):
            raise AppError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "race_day_out_of_range",
                "The race lies between today and two years from now",
            )
        goal = self.db.scalar(select(SeasonGoal).where(SeasonGoal.user_id == self.user_id))
        if self.on(data.day) is not None or (goal is not None and goal.day == data.day):
            raise AppError(status.HTTP_409_CONFLICT, "race_day_taken", "There is a race on this day already")

    def write(self, data: RaceWrite, race_id: int | None = None) -> PlanRace:
        row = self.get(race_id) if race_id is not None else None
        self._check(data, row)
        if row is None:
            ahead = select(func.count()).where(PlanRace.user_id == self.user_id, PlanRace.day >= self.today)
            if (self.db.scalar(ahead) or 0) >= MAX_AHEAD:
                raise AppError(status.HTTP_409_CONFLICT, "too_many_races", "Too many races ahead", max_races=MAX_AHEAD)
            row = PlanRace(user_id=self.user_id, created_at=self.now)
            self.db.add(row)
        row.sport, row.format, row.day, row.minutes = data.sport, data.format, data.day, data.minutes
        row.name = data.name.strip() or rules().format(data.sport, data.format).label
        self.db.flush()
        return row

    def read(self, row: PlanRace) -> RaceRead:
        return RaceRead(
            id=row.id,
            sport=row.sport,
            format=row.format,
            day=row.day,
            name=row.name,
            minutes=row.minutes,
            expected=row.minutes or rules().side_race(row.sport, row.format).minutes,
            days_left=(row.day - self.today).days,
        )

    def ahead(self) -> list[RaceRead]:
        return [self.read(row) for row in self.rows(self.today)]
