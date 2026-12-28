"""What other apps show of a person's training: one day with its week, or several days."""

from collections import defaultdict
from datetime import date, timedelta

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models.activity import Activity
from app.models.garmin import GarminLink
from app.models.user import User
from app.schemas.overview import (
    DayTotal,
    DoneActivity,
    OverviewAdvice,
    OverviewBalance,
    OverviewChallenge,
    OverviewDay,
    OverviewDays,
    OverviewGoal,
    OverviewReadiness,
    OverviewToday,
    OverviewWeek,
    OverviewWorkouts,
    PlannedSession,
    Workout,
)
from app.services.balance_service import BalanceService
from app.services.history_service import monday
from app.services.intensity import intensity
from app.services.plan_service import PlanService
from app.services.recovery_service import RecoveryService

MAX_RANGE_DAYS = 62
LAST_DAYS = 28


def check_day(day: date | None, today: date) -> date:
    day = day or today
    if day not in (today, today + timedelta(days=1)):
        raise AppError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "date_out_of_range",
            "Only today or tomorrow",
            today=today.isoformat(),
        )
    return day


def check_range(start: date | None, end: date | None, today: date) -> tuple[date, date]:
    """The asked days (both included): this week, Monday to Sunday, unless told otherwise."""
    start = start or monday(today)
    end = end or start + timedelta(days=6)
    if end < start:
        raise AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_range", "The range ends before it starts")
    if (end - start).days >= MAX_RANGE_DAYS:
        raise AppError(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "range_too_long", "Range too long", max_days=MAX_RANGE_DAYS
        )
    return start, end


def _minutes(activities: list[Activity]) -> int:
    return round(sum(activity.seconds for activity in activities) / 60)


def _load(activities: list[Activity]) -> int | None:
    """Garmin's load added up: 0 for nothing done, null when it was done and Garmin has no value."""
    known = [activity.load for activity in activities if activity.load is not None]
    return round(sum(known)) if known or not activities else None


class OverviewService:
    def __init__(self, db: Session, user: User, plan: PlanService, recovery: RecoveryService, balance: BalanceService):
        self.db = db
        self.user = user
        self.plan = plan
        self.recovery = recovery
        self.balance = balance

    def _activities(self, start: date, end: date) -> dict[date, list[Activity]]:
        found = self.db.scalars(
            select(Activity)
            .where(Activity.user_id == self.user.id, Activity.day >= start, Activity.day <= end)
            .order_by(Activity.started_local, Activity.id)
        )
        days: dict[date, list[Activity]] = defaultdict(list)
        for activity in found:
            days[activity.day].append(activity)
        return days

    def _planned(self, start: date, end: date) -> dict[date, list[PlannedSession]]:
        days: dict[date, list[PlannedSession]] = defaultdict(list)
        for row, done in self.plan.sessions(start, end):
            days[row.day].append(
                PlannedSession(id=row.id, sport=row.group, kind=row.kind, minutes=row.minutes, done=done)
            )
        return days

    def _readiness(self, day: date) -> OverviewReadiness | None:
        """Only for today: nobody knows how they are tomorrow."""
        level = self.recovery.level() if day == self.recovery.today else None
        return OverviewReadiness(level=level) if level is not None else None

    def _balance(self, day: date) -> OverviewBalance | None:
        """What the balance says in rennma, in short. Whoever is ill or injured finds out why only there."""
        if day != self.recovery.today:
            return None
        found = self.balance.in_short()
        advice, challenge = found.advice, found.challenge
        return OverviewBalance(
            asks_feeling=found.asks_feeling,
            advice=OverviewAdvice(
                level=advice.level, sport=advice.group, minutes_from=advice.minutes_from, minutes_to=advice.minutes_to
            )
            if advice is not None
            else None,
            session=found.session,
            challenge=OverviewChallenge(text=challenge.text, done=challenge.done) if challenge is not None else None,
        )

    def _goal(self, day: date) -> OverviewGoal | None:
        goal = self.plan.goal_read(day)
        return OverviewGoal(name=goal.name, date=goal.day, days_left=goal.days_left) if goal is not None else None

    @staticmethod
    def _done(activities: list[Activity]) -> list[DoneActivity]:
        return [
            DoneActivity(
                id=activity.id,
                sport=activity.group,
                minutes=_minutes([activity]),
                meters=activity.meters,
                load=_load([activity]),
                started_at=activity.started_local,
            )
            for activity in activities
        ]

    def day(self, day: date) -> OverviewToday:
        week = monday(day), monday(day) + timedelta(days=6)
        first = day - timedelta(days=LAST_DAYS - 1)
        activities = self._activities(min(first, week[0]), week[1])
        in_week = [activity for on, found in activities.items() if week[0] <= on <= week[1] for activity in found]
        last_days = [first + timedelta(days=n) for n in range(LAST_DAYS)]
        planned = self._planned(*week)
        in_plan = self.plan.has_week(week[0])
        return OverviewToday(
            date=day,
            planned=planned.get(day, []),
            done=self._done(activities.get(day, [])),
            week=OverviewWeek(
                start=week[0],
                end=week[1],
                minutes_done=_minutes(in_week),
                minutes_planned=sum(s.minutes for found in planned.values() for s in found) if in_plan else None,
                load=_load(in_week),
            ),
            last_days=[
                DayTotal(date=on, minutes=_minutes(activities.get(on, [])), load=_load(activities.get(on, [])))
                for on in last_days
            ],
            goal=self._goal(day),
            readiness=self._readiness(day),
            balance=self._balance(day),
        )

    def workouts(self, since: date | None, today: date) -> OverviewWorkouts:
        """Every activity there is; only the columns it takes, since these can be thousands."""
        floors = self.db.scalar(select(GarminLink.heart_zones).where(GarminLink.user_id == self.user.id))
        query = select(
            Activity.id,
            Activity.day,
            Activity.group,
            Activity.seconds,
            Activity.meters,
            Activity.load,
            Activity.heart_rate,
            Activity.zone1,
            Activity.zone2,
            Activity.zone3,
            Activity.zone4,
            Activity.zone5,
        ).where(Activity.user_id == self.user.id)
        if since is not None:
            query = query.where(Activity.day >= since)
        found = []
        rows = self.db.execute(query.order_by(Activity.started_local, Activity.id))
        for number, day, group, seconds, meters, load, heart_rate, *zones in rows:
            found.append(
                Workout(
                    id=number,
                    date=day,
                    sport=group,
                    minutes=round(seconds / 60),
                    km=round(meters / 1000, 2) if meters is not None else None,
                    intensity=intensity(None if None in zones else zones, heart_rate, floors),
                    load=round(load) if load is not None else None,
                )
            )
        return OverviewWorkouts(today=today, workouts=found)

    def days(self, start: date, end: date, today: date) -> OverviewDays:
        activities, planned = self._activities(start, end), self._planned(start, end)
        every = [start + timedelta(days=n) for n in range((end - start).days + 1)]
        return OverviewDays(
            today=today,
            start=start,
            end=end,
            days=[
                OverviewDay(date=on, planned=planned.get(on, []), done=self._done(activities.get(on, [])))
                for on in every
            ],
        )
