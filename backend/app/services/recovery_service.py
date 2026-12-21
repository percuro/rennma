"""How ready the person is today, and what the rule book suggests for today's session.

The level rests on two things only, because the sources of the rule carry no more: the person's own
impression first, and the HRV of the last week against their own normal range. Sleep, resting heart
rate and Body Battery are shown beside it and count for nothing. A suggestion never changes the plan.
"""

from datetime import date, timedelta
from statistics import fmean

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.daily import DailyValues
from app.schemas.recovery import DayRead, HrvRead, ReadinessRead, RecoveryRead, SuggestionRead
from app.services import planning
from app.services.plan_matching import state_of
from app.services.plan_service import PlanService, rules, to_session

SHOWN_DAYS = 7
# Fewer nights of the last seven say nothing about the week
WEEK_NIGHTS = 3
LEVELS = {"keep": "good", "easier": "easy", "rest": "rest"}


def _week(day: date, *sessions: planning.Session) -> planning.WeekPlan:
    """suggest_today only looks at the sessions of a week; the frame around them stays empty."""
    frame = planning.WeekFrame(0, day, planning.Phase.GENERAL, 0, planning.Zones(), {})
    return planning.WeekPlan(frame, sessions)


class RecoveryService:
    def __init__(self, db: Session, user_id: int, today: date, plan: PlanService):
        self.db = db
        self.user_id = user_id
        self.today = today
        self.plan = plan

    def _days(self) -> dict[date, DailyValues]:
        first = self.today - timedelta(days=rules()["today"]["hrv_baseline_days"] - 1)
        query = select(DailyValues).where(
            DailyValues.user_id == self.user_id, DailyValues.day >= first, DailyValues.day <= self.today
        )
        return {row.day: row for row in self.db.scalars(query.order_by(DailyValues.day))}

    def _hrv(self, days: dict[date, DailyValues]) -> HrvRead:
        book = rules()
        nights = [(day, row.hrv) for day, row in days.items() if row.hrv is not None]
        since = self.today - timedelta(days=book["today"]["hrv_window_days"] - 1)
        week = [value for day, value in nights if day >= since]
        normal = planning.hrv_range([value for _, value in nights], book)
        latest = next((row.hrv_learning for row in reversed(days.values()) if row.hrv_learning is not None), False)
        return HrvRead(
            week_mean=fmean(week) if len(week) >= WEEK_NIGHTS else None,
            low=normal[0] if normal else None,
            high=normal[1] if normal else None,
            nights=len(nights),
            needed=book["today"]["hrv_baseline_days"] // 2,
            learning=bool(latest),
        )

    def _measured(self, days: dict[date, DailyValues], hrv: HrvRead) -> planning.Readiness:
        row = days.get(self.today)
        return planning.Readiness(
            feeling=row.feeling if row is not None else None,
            hrv_week_mean=hrv.week_mean,
            hrv_range=(hrv.low, hrv.high) if hrv.low is not None and hrv.high is not None else None,
        )

    def _readiness(self, known: planning.Readiness) -> ReadinessRead:
        based_on = []
        if known.feeling is not None:
            based_on.append("feeling")
        if known.hrv_week_mean is not None and known.hrv_range is not None:
            based_on.append("hrv")
        level = None
        if based_on:
            # What would hold for a hard session: that is what the form of a day decides about
            hard = planning.Session(
                self.today, planning.Modality.RUN, planning.Kind.THRESHOLD, 60, planning.Zones(low=40, mid=20)
            )
            level = LEVELS[planning.suggest_today(_week(self.today, hard), self.today, known, rules()).action]
        return ReadinessRead(level=level, feeling=known.feeling, based_on=based_on)

    def level(self) -> str | None:
        days = self._days()
        return self._readiness(self._measured(days, self._hrv(days))).level

    def _suggestion(self, known: planning.Readiness) -> SuggestionRead | None:
        rows, matched = self.plan.day_sessions()
        waiting = [(to_session(row), row) for row in rows if state_of(row, matched, self.today) == "planned"]
        found = planning.suggest_today(_week(self.today, *(s for s, _ in waiting)), self.today, known, rules())
        if found.session is None:
            return None
        row = next(row for session, row in waiting if session is found.session)
        return SuggestionRead(
            action=found.action,
            session=self.plan.session_row(row, matched),
            minutes=found.replacement.minutes if found.replacement else None,
            notes=list(found.notes),
        )

    def read(self) -> RecoveryRead:
        days = self._days()
        hrv = self._hrv(days)
        known = self._measured(days, hrv)
        readiness = self._readiness(known)
        shown = [self.today - timedelta(days=n) for n in reversed(range(SHOWN_DAYS))]
        return RecoveryRead(
            today=self.today,
            readiness=readiness,
            suggestion=self._suggestion(known) if readiness.level is not None else None,
            hrv=hrv,
            days=[_day_read(day, days.get(day)) for day in shown],
        )

    def set_feeling(self, feeling: int | None) -> RecoveryRead:
        row = self._days().get(self.today)
        if row is None:
            row = DailyValues(user_id=self.user_id, day=self.today)
            self.db.add(row)
        row.feeling = feeling
        self.db.commit()
        return self.read()


def _day_read(day: date, row: DailyValues | None) -> DayRead:
    names = [name for name in DayRead.model_fields if name != "day"]
    return DayRead(day=day, **{name: getattr(row, name) if row is not None else None for name in names})
