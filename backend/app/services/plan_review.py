"""Planned against done, one week at a time. Read only: nothing here changes a plan.

The verdict compares minutes, since that is what the plan is made of. Whether it was as hard as
planned is said beside it, from the times in the heart rate zones, and only for activities that
have them. Low, middling and hard are Garmin's zones 1 and 2, 3, and 4 and 5, as in the targets.
"""

from datetime import date, timedelta

from fastapi import status
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models.activity import Activity
from app.models.plan import STATE_SKIPPED, PlanSession, PlanWeek
from app.schemas.review import DoneWeek, PlannedWeek, ReviewGroup, ReviewRead, ReviewWeek, ZoneMinutes
from app.services import planning
from app.services.activity_groups import GROUPS, STRENGTH
from app.services.history_service import monday
from app.services.plan_matching import is_done, match

WEEKS = 8
# Minutes done of those planned: within this it was the plan
AS_PLANNED = (0.85, 1.15)
# So much more of the time (as a share) above easy than planned is worth a word
HARDER = 0.1
_HARD = (planning.Kind.THRESHOLD, planning.Kind.INTERVALS, planning.Kind.RACE)


class PlanReview:
    def __init__(self, db: Session, user_id: int, today: date):
        self.db = db
        self.user_id = user_id
        self.today = today

    def _activities(self, start: date, end: date) -> list[Activity]:
        query = select(Activity).where(Activity.user_id == self.user_id, Activity.day >= start, Activity.day <= end)
        return list(self.db.scalars(query.order_by(Activity.started_local, Activity.id)))

    def _weeks(self, start: date, end: date) -> dict[date, PlanWeek]:
        query = select(PlanWeek).where(PlanWeek.user_id == self.user_id, PlanWeek.start >= start, PlanWeek.start <= end)
        return {week.start: week for week in self.db.scalars(query)}

    def _earlier(self, start: date) -> bool:
        activity = exists().where(Activity.user_id == self.user_id, Activity.day < start)
        week = exists().where(PlanWeek.user_id == self.user_id, PlanWeek.start < start)
        return bool(self.db.scalar(select(activity | week)))

    def read(self, day: date | None) -> ReviewRead:
        this_week = monday(self.today)
        start = monday(day) if day is not None else this_week
        if start > this_week:
            raise AppError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "date_out_of_range",
                "Only weeks that have begun",
                today=self.today.isoformat(),
            )
        end = start + timedelta(days=6)
        first = start - timedelta(weeks=WEEKS - 1)
        activities, weeks = self._activities(first, end), self._weeks(first, start)
        here = [activity for activity in activities if activity.day >= start]
        sessions = list(weeks[start].sessions) if start in weeks else None
        planned = self._planned(sessions) if sessions is not None else None
        done = self._done(here, sessions)
        series = []
        for n in range(WEEKS):
            monday_of = first + timedelta(weeks=n)
            seconds = sum(a.seconds for a in activities if monday(a.day) == monday_of)
            row = weeks.get(monday_of)
            series.append(
                ReviewWeek(
                    start=monday_of,
                    planned=sum(session.minutes for session in row.sessions) if row is not None else None,
                    done=round(seconds / 60),
                )
            )
        return ReviewRead(
            today=self.today,
            start=start,
            end=end,
            planned=planned,
            done=done,
            groups=self._groups(here, sessions or []),
            verdict=self._verdict(start == this_week, planned, done),
            notes=self._notes(start == this_week, planned, done),
            weeks=series,
            earlier=self._earlier(start),
        )

    def _planned(self, sessions: list[PlanSession]) -> PlannedWeek:
        zones = [0.0, 0.0, 0.0]
        for session in sessions:
            if session.group != STRENGTH:
                for n, minutes in enumerate((session.zone_low, session.zone_mid, session.zone_high)):
                    zones[n] += minutes
        return PlannedWeek(
            sessions=len(sessions),
            hard=sum(session.kind in _HARD for session in sessions),
            minutes=sum(session.minutes for session in sessions),
            minutes_so_far=sum(session.minutes for session in sessions if session.day < self.today),
            zones=ZoneMinutes(low=round(zones[0]), mid=round(zones[1]), high=round(zones[2])),
        )

    @staticmethod
    def _done(activities: list[Activity], sessions: list[PlanSession] | None) -> DoneWeek:
        loads = [activity.load for activity in activities if activity.load is not None]
        zones = [activity.zones for activity in activities if activity.group != STRENGTH and activity.zones]
        seconds = [sum(values) for values in zip(*zones, strict=True)] if zones else [0] * 5
        low, mid, high = seconds[0] + seconds[1], seconds[2], seconds[3] + seconds[4]
        matched = match(sessions, activities) if sessions is not None else {}
        finished = [session for session in sessions or [] if is_done(session, matched)]
        with_plan = sessions is not None
        return DoneWeek(
            activities=len(activities),
            minutes=round(sum(activity.seconds for activity in activities) / 60),
            load=round(sum(loads)) if loads or not activities else None,
            sessions=len(finished) if with_plan else None,
            hard=sum(session.kind in _HARD for session in finished) if with_plan else None,
            skipped=sum(session.state == STATE_SKIPPED for session in sessions) if with_plan else None,
            extra=len(activities) - len(matched) if with_plan else None,
            zones=ZoneMinutes(low=round(low / 60), mid=round(mid / 60), high=round(high / 60))
            if low + mid + high
            else None,
            zones_minutes=round((low + mid + high) / 60),
        )

    @staticmethod
    def _groups(activities: list[Activity], sessions: list[PlanSession]) -> list[ReviewGroup]:
        rows = []
        for group in GROUPS:
            planned = sum(session.minutes for session in sessions if session.group == group)
            done = round(sum(activity.seconds for activity in activities if activity.group == group) / 60)
            if planned or done:
                rows.append(ReviewGroup(group=group, planned=planned, done=done))
        return rows

    @staticmethod
    def _verdict(running: bool, planned: PlannedWeek | None, done: DoneWeek) -> str:
        if planned is None or not planned.minutes:
            return "no_plan"
        if running:
            return "running"
        share = done.minutes / planned.minutes
        return "less" if share < AS_PLANNED[0] else "more" if share > AS_PLANNED[1] else "as_planned"

    @staticmethod
    def _notes(running: bool, planned: PlannedWeek | None, done: DoneWeek) -> list[str]:
        if planned is None or running:
            return []
        notes = []
        if (done.hard or 0) < planned.hard:
            notes.append("hard_missed")
        whole = planned.zones.low + planned.zones.mid + planned.zones.high
        # Zones for a small part of the week say nothing about the week
        if done.zones is not None and whole and done.zones_minutes >= done.minutes / 2:
            meant = (planned.zones.mid + planned.zones.high) / whole
            was = (done.zones.mid + done.zones.high) / max(done.zones_minutes, 1)
            if was - meant >= HARDER:
                notes.append("harder_than_planned")
        return notes
