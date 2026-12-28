"""What the balance of a day offers for the planned sessions, and what the person makes of it.

The rule book suggests (planning/today.py), the person decides with one tap, and everything can be
taken back until the day is over. Targets and calendar follow, since both read the stored session.
A race is never touched.

Today's sessions are judged by how the person is. The later days of this week only by an injury and a
vacation: how somebody will be tomorrow, nobody knows.
"""

from datetime import date, timedelta

from fastapi import status

from app.errors import AppError
from app.models.plan import STATE_SKIPPED, PlanSession
from app.schemas.balance import SessionAdvice
from app.schemas.plan import RuleRead
from app.services import adapted, planning, rule_texts
from app.services.history_service import monday
from app.services.plan_blocks import WEEK, rules
from app.services.plan_matching import is_done, match, state_of
from app.services.plan_service import PlanService
from app.services.planning import Allowed, Kind, Modality
from app.services.recovery_service import RecoveryService

# Nothing is known of how the person will be on a later day; only an injury or a vacation counts for it
_LATER = planning.Readiness(None, None, None)


class AdaptationService:
    def __init__(self, plan: PlanService, recovery: RecoveryService, lang: str):
        self.db = plan.db
        self.plan = plan
        self.recovery = recovery
        self.health = plan.health
        self.today = plan.today
        self.lang = lang

    # --- What is offered ------------------------------------------------------

    def _rows(self, start: date, end: date, skipped: bool = False) -> tuple[list[PlanSession], dict]:
        rows = [row for row, _ in self.plan.sessions(start, end, skipped)]
        return rows, match(rows, self.plan.activities(start, end))

    def sessions_today(self) -> list[SessionAdvice]:
        """Every session of today, the endurance ones first."""
        rows, matched = self.plan.day_sessions()
        rows.sort(key=lambda row: (row.kind == Kind.STRENGTH, row.id))
        return [self._advice(row, matched, self.recovery.known) for row in rows]

    def sessions_later(self) -> list[SessionAdvice]:
        """What an injury or a vacation concerns on the later days of this week."""
        sunday = monday(self.today) + WEEK - timedelta(days=1)
        rows, matched = self._rows(self.today + timedelta(days=1), sunday, skipped=True)
        found = [self._advice(row, matched, _LATER) for row in rows if self._concerned(row)]
        return [advice for advice in found if advice.notes or advice.session.adaptation]

    def _concerned(self, row: PlanSession) -> bool:
        if row.adaptation is not None:
            # What changed places with today's session is told there
            return row.adaptation["action"] != adapted.MOVED
        found = self.health.sports_on(row.day).get(Modality(row.modality))
        if row.kind == Kind.RACE:
            # A race on a vacation was planned with it
            return found is not None and found.level is not Allowed.FREE
        return found is not None

    def _advice(self, row: PlanSession, matched: dict, known: planning.Readiness) -> SessionAdvice:
        read = self.plan.session_row(row, matched)
        if state_of(row, matched, self.today) != "planned" or row.adaptation is not None:
            return SessionAdvice(session=read, action="keep", notes=[], options=[], why=[])
        found = planning.suggest(adapted.to_session(row), known, rules(), self.plan.around(row.day))
        swap = self._swap(row) if self._movable(found, known) else None
        other = found.replacement
        return SessionAdvice(
            session=read,
            action=found.action,
            minutes=other.minutes if other is not None else None,
            modality=other.modality.value if other is not None else None,
            notes=list(found.notes),
            options=self._options(found, known, swap),
            move_to=swap.day if swap is not None else None,
            why=[RuleRead(**rule_texts.explain(rules(), rule, self.lang)) for rule in found.why],
        )

    def _movable(self, found: planning.Suggestion, known: planning.Readiness) -> bool:
        """Another day helps against a bad one, and not against an illness or an injury."""
        if found.action != "easier" or known.limit is not None:
            return False
        return self.health.sports_on(found.session.day).get(found.session.modality) is None

    @staticmethod
    def _options(found: planning.Suggestion, known: planning.Readiness, swap: PlanSession | None) -> list[str]:
        if found.session.kind is Kind.RACE or found.action == "keep":
            return []
        if found.action == "easier":
            return ["easier", "move", "keep"] if swap is not None else ["easier", "keep"]
        if found.action == "replace":
            return ["replace", "skip", "keep"]
        # They feel really bad: a hard session can still become an easy one
        impossible = {"sport_blocked", "away"} & set(found.notes)
        easy_left = known.limit is None and found.session.hard and not impossible
        return ["easier", "skip", "keep"] if easy_left else ["skip", "keep"]

    def _swap(self, row: PlanSession) -> PlanSession | None:
        """The easy session of a later day it can change places with."""
        start = monday(row.day)
        rows, matched = self._rows(start - WEEK, start + 2 * WEEK - timedelta(days=1))
        pairs = [(adapted.to_session(other), other) for other in rows]
        fixed = frozenset(
            other.day
            for other in rows
            if other.week_id == row.week_id
            and (
                is_done(other, matched)
                or other.adaptation is not None
                or other.state is not None
                or self._away(row, other.day)
                or self._away(other, row.day)
            )
        )
        own = next(session for session, other in pairs if other.id == row.id)
        found = planning.swap_day(own, [session for session, _ in pairs], fixed, self.today)
        return next((other for session, other in pairs if session is found), None) if found is not None else None

    def _away(self, row: PlanSession, day: date) -> bool:
        """Whether a vacation makes the session impossible on that day."""
        return self.health.sports_on(day).get(Modality(row.modality), planning.FREE).away

    # --- What the person makes of it ------------------------------------------

    def _open(self, session_id: int) -> PlanSession:
        row = self.plan.own_session(session_id)
        if row.day < self.today or is_done(row, self.plan.matched(row.week)):
            raise AppError(status.HTTP_409_CONFLICT, "session_done", "What is done or over stays as it is")
        return row

    def apply(self, session_id: int, action: str) -> None:
        row = self._open(session_id)
        if monday(row.day) != monday(self.today):
            raise AppError(status.HTTP_409_CONFLICT, "not_offered", "Only sessions of this week")
        known = self.recovery.known if row.day == self.today else _LATER
        advice = self._advice(row, {}, known)
        if action not in advice.options:
            raise AppError(status.HTTP_409_CONFLICT, "not_offered", "This is not offered for the session now")
        if action == "keep":
            adapted.note(row, adapted.KEPT, self.today, {})
        elif action == "skip":
            adapted.note(row, adapted.SKIPPED, self.today, {"state": row.state})
            row.state = STATE_SKIPPED
        elif action == "move":
            self._move(row, self._swap(row))
        else:
            self._rewrite(row, action, known)
        row.changed_at = self.plan.now
        self.db.commit()

    def accept_vacation(self) -> None:
        """What is suggested for the sessions of this week that cannot be done on the vacation, for all of them."""
        for advice in (*self.sessions_today(), *self.sessions_later()):
            if "away" in advice.notes:
                self.apply(advice.session.id, "replace" if advice.action == "replace" else "skip")

    def _move(self, row: PlanSession, other: PlanSession) -> None:
        for session, partner in ((row, other), (other, row)):
            adapted.note(session, adapted.MOVED, self.today, {"day": session.day.isoformat()}, partner)
        row.day, other.day = other.day, row.day
        other.changed_at = self.plan.now

    def _rewrite(self, row: PlanSession, action: str, known: planning.Readiness) -> None:
        session, around = adapted.to_session(row), self.plan.around(row.day)
        other = planning.suggest(session, known, rules(), around).replacement
        if other is None:
            # Resting was the suggestion, and they would rather do it easily
            other = planning.soften(session, planning.FREE, rules())
        new = {**adapted.content(other), "why": [adapted.WHY]}
        before = {name: value for name in new if (value := getattr(row, name)) != new[name]}
        adapted.note(row, adapted.REPLACED if action == "replace" else adapted.EASIER, self.today, before)
        for name, value in new.items():
            setattr(row, name, value)

    def take_back(self, session_id: int) -> None:
        """As it was before."""
        row = self._open(session_id)
        if row.adaptation is None:
            raise AppError(status.HTTP_409_CONFLICT, "nothing_to_undo", "Nothing was changed about it")
        both = [session for session in (row, adapted.partner(row)) if session is not None and session.adaptation]
        for session in both:
            if not adapted.can_undo(session, is_done(session, self.plan.matched(session.week)), self.today):
                raise AppError(status.HTTP_409_CONFLICT, "session_done", "What is done or over stays as it is")
        for session in both:
            for name, value in session.adaptation["before"].items():
                setattr(session, name, date.fromisoformat(value) if name == "day" else value)
            session.adaptation, session.changed_at = None, self.plan.now
        self.db.commit()
