"""How ready the person is today, and what the rule book suggests for today's session.

An illness goes before everything, then the person's own impression. If that is middling or missing,
two things can turn a hard session into an easy one: a low HRV of the last week against their own
normal range, and a short night together with a raised resting heart rate. Body Battery and stress are
shown beside it and count for nothing. An injury limits its sports and leaves the level as it is.

A suggestion never changes the plan; the person does (app/services/adaptation.py).
"""

from dataclasses import replace
from datetime import date, timedelta
from functools import cached_property
from statistics import fmean

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.daily import DailyValues
from app.schemas.recovery import DayRead, HrvRead, ReadinessRead, RecoveryRead, SuggestionRead
from app.services import planning
from app.services.adapted import to_session
from app.services.effort import trained
from app.services.plan_matching import state_of
from app.services.plan_service import PlanService, rules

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
        self.health = plan.health

    # --- What is known --------------------------------------------------------

    @cached_property
    def days(self) -> dict[date, DailyValues]:
        """Day → values: as far back as something is compared, much further only with a cycle to compare by."""
        book = rules()
        back = book["today"]["hrv_baseline_days"]
        if self.health.period_starts():
            back = max(back, (book["cycle"]["min_cycles"] + 1) * book["cycle"]["longest_days"])
        first = self.today - timedelta(days=back - 1)
        query = select(DailyValues).where(
            DailyValues.user_id == self.user_id, DailyValues.day >= first, DailyValues.day <= self.today
        )
        return {row.day: row for row in self.db.scalars(query.order_by(DailyValues.day))}

    @cached_property
    def _well(self) -> dict[date, DailyValues]:
        """Without the days of an illness: they would bend what is usual."""
        return {day: row for day, row in self.days.items() if not self.health.sick(day)}

    def _compared(self, name: str, days: dict[date, DailyValues]) -> planning.Comparison:
        book = rules()
        nights = {day: value for day, row in days.items() if (value := getattr(row, name)) is not None}
        window, baseline = book["today"]["hrv_window_days"], book["today"]["hrv_baseline_days"]
        return planning.compare(nights, self.health.period_starts(), self.today, window, baseline, book)

    @cached_property
    def hrv_nights(self) -> planning.Comparison:
        return self._compared("hrv", self._well)

    @cached_property
    def pulse_nights(self) -> planning.Comparison:
        """The nights before this one."""
        return self._compared("resting_heart_rate", {d: row for d, row in self._well.items() if d < self.today})

    @cached_property
    def night(self) -> planning.Night:
        """The last night against the usual ones."""
        since = self.today - timedelta(days=rules()["today"]["hrv_baseline_days"] - 1)
        sleeps = [r.sleep_seconds for d, r in self._well.items() if since <= d < self.today and r.sleep_seconds]
        row = self.days.get(self.today)
        return planning.judge_night(
            row.sleep_seconds if row is not None else None,
            row.resting_heart_rate if row is not None else None,
            sleeps,
            self.pulse_nights.normal,
            rules(),
        )

    @cached_property
    def hrv(self) -> HrvRead:
        book, nights = rules(), self.hrv_nights
        normal = planning.hrv_range(nights.normal, book)
        latest = next((r.hrv_learning for r in reversed(self.days.values()) if r.hrv_learning is not None), False)
        return HrvRead(
            week_mean=fmean(nights.week) if len(nights.week) >= WEEK_NIGHTS else None,
            low=normal[0] if normal else None,
            high=normal[1] if normal else None,
            nights=len(nights.normal),
            needed=book["today"]["hrv_baseline_days"] // 2,
            learning=bool(latest),
        )

    @cached_property
    def known(self) -> planning.Readiness:
        row, hrv = self.days.get(self.today), self.hrv
        ill = self.health.illness_on(self.today)
        yesterday = self.today - timedelta(days=1)
        return planning.Readiness(
            feeling=row.feeling if row is not None else None,
            hrv_week_mean=hrv.week_mean,
            hrv_range=(hrv.low, hrv.high) if hrv.low is not None and hrv.high is not None else None,
            hrv_doubtful=self.hrv_nights.doubtful,
            # A heart rate that may be raised by the cycle is no sign of a bad night
            night_poor=self.night.poor and not self.pulse_nights.doubtful,
            hard_yesterday=any(t.hard for t in trained(self.db, self.user_id, yesterday, yesterday)),
            limit=ill.limit,
            ill=ill.ill,
        )

    # --- What follows from it -------------------------------------------------

    @cached_property
    def readiness(self) -> ReadinessRead:
        known, based_on = self.known, []
        if known.limit is not None:
            based_on.append("illness")
        if known.feeling is not None:
            based_on.append("feeling")
        if known.hrv_week_mean is not None and known.hrv_range is not None:
            based_on.append("hrv")
        if known.night_poor:
            based_on.append("night")
        level = None
        if based_on:
            # What would hold for a hard session: that is what the form of a day decides about. That
            # yesterday was hard is a reason to train easily, not a worse form
            hard = planning.Session(
                self.today, planning.Modality.RUN, planning.Kind.THRESHOLD, 60, planning.Zones(low=40, mid=20)
            )
            level = LEVELS[planning.suggest(hard, replace(known, hard_yesterday=False), rules()).action]
        return ReadinessRead(level=level, feeling=known.feeling, based_on=based_on)

    def level(self) -> str | None:
        return self.readiness.level

    def _suggestion(self) -> SuggestionRead | None:
        rows, matched = self.plan.day_sessions()
        waiting = [
            (to_session(row), row)
            for row in rows
            if state_of(row, matched, self.today) == "planned" and row.adaptation is None
        ]
        week = _week(self.today, *(session for session, _ in waiting))
        found = planning.suggest_today(week, self.today, self.known, rules(), self.plan.around(self.today))
        if found.session is None:
            return None
        row = next(row for session, row in waiting if session is found.session)
        return SuggestionRead(
            action=found.action,
            session=self.plan.session_row(row, matched),
            minutes=found.replacement.minutes if found.replacement else None,
            modality=found.replacement.modality.value if found.replacement else None,
            notes=list(found.notes),
        )

    def read(self) -> RecoveryRead:
        shown = [self.today - timedelta(days=n) for n in reversed(range(SHOWN_DAYS))]
        something = self.readiness.level is not None or self.health.sports_on(self.today)
        return RecoveryRead(
            today=self.today,
            readiness=self.readiness,
            suggestion=self._suggestion() if something else None,
            hrv=self.hrv,
            days=[_day_read(day, self.days.get(day)) for day in shown],
        )

    def say_feeling(self, feeling: int | None, skipped: bool = False) -> None:
        """skipped: they would rather not say today, so the question is not put again."""
        row = self.days.get(self.today)
        if row is None:
            row = DailyValues(user_id=self.user_id, day=self.today)
            self.db.add(row)
        row.feeling, row.feeling_skipped = feeling, skipped and feeling is None
        self.db.commit()
        for name in ("days", "_well", "hrv_nights", "pulse_nights", "night", "hrv", "known", "readiness"):
            self.__dict__.pop(name, None)

    def set_feeling(self, feeling: int | None) -> RecoveryRead:
        self.say_feeling(feeling)
        return self.read()


def _day_read(day: date, row: DailyValues | None) -> DayRead:
    names = [name for name in DayRead.model_fields if name != "day"]
    return DayRead(day=day, **{name: getattr(row, name) if row is not None else None for name in names})
