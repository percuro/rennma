"""What stayed undone: some time without any training, and the session that was missed yesterday.

Both are only asked about, and only once. Nothing is made up for by itself, and nothing here says that
somebody should have trained: a gap can be a watch that lay in a drawer.

Nothing here commits: that is the plan's business (services/plan_service.py).
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.models.garmin import GarminLink
from app.models.plan import STATE_DONE, STATE_SKIPPED, PlanSession, TrainingProfile
from app.services import planning
from app.services.health_service import HealthService

# So many days in a row without training are more than a few missed sessions
PAUSE_DAYS = 10
# After the first training again there is still this much time to answer
ANSWER_DAYS = 3
# Whoever was away longer than this begins with a new goal anyway
OLDEST = timedelta(days=400)
# With Garmin connected, a break only counts if the import is not older than this
FRESH = timedelta(hours=36)
# Whoever did nothing for longer is not asked about every single day of it
LATELY = timedelta(days=5)
_HARD = {planning.Kind.THRESHOLD, planning.Kind.INTERVALS, planning.Kind.RACE}


@dataclass(frozen=True)
class Pause:
    # Full days without training
    days: int
    # The last day of training before them: what an answer is remembered by
    last: date
    # Whether there was training again since
    over: bool


class PlanGaps:
    def __init__(self, db: Session, user_id: int, today: date, now: datetime, health: HealthService):
        self.db = db
        self.user_id = user_id
        self.today = today
        self.now = now
        self.health = health

    # --- A break --------------------------------------------------------------

    def pause(self, profile: TrainingProfile, since: date) -> Pause | None:
        """The break to ask about. since: first day of the plan; what lies before it has no plan to ask about."""
        found = self._pause()
        if found is None or found.last < since:
            return None
        if profile.pause_answered is not None and profile.pause_answered >= found.last:
            return None
        return None if self._explained(found) or not self._imported(self.now - FRESH) else found

    def _pause(self) -> Pause | None:
        days = self._trained()
        if not days:
            return None
        if (free := (self.today - days[-1]).days - 1) >= PAUSE_DAYS:
            return Pause(free, days[-1], over=False)
        for before, after in reversed(list(zip(days, days[1:], strict=False))):
            if (self.today - after).days > ANSWER_DAYS:
                break
            if (free := (after - before).days - 1) >= PAUSE_DAYS:
                return Pause(free, before, over=True)
        return None

    def _trained(self) -> list[date]:
        """The days with any training, also what was only ticked off."""
        oldest = self.today - OLDEST
        done = select(Activity.day).where(
            Activity.user_id == self.user_id, Activity.day >= oldest, Activity.day <= self.today
        )
        ticked = select(PlanSession.day).where(
            PlanSession.user_id == self.user_id,
            PlanSession.state == STATE_DONE,
            PlanSession.day >= oldest,
            PlanSession.day <= self.today,
        )
        return sorted({*self.db.scalars(done), *self.db.scalars(ticked)})

    def _entered(self, day: date) -> bool:
        """Whether an illness, an injury or a vacation holds on that day: they have their own questions
        and their own way back."""
        return (
            self.health.sick(day)
            or self.health.on_vacation(day)
            or any(sport.level is not planning.Allowed.FREE for sport in self.health.limits_on(day).values())
        )

    def _explained(self, pause: Pause) -> bool:
        days = [pause.last + timedelta(days=n) for n in range(1, pause.days + 1)]
        return self._entered(self.today) or sum(not self._entered(day) for day in days) < PAUSE_DAYS

    def _imported(self, since: datetime) -> bool:
        """With Garmin connected, whether it was asked since then: else the training may only not be here yet."""
        link = self.db.scalar(select(GarminLink).where(GarminLink.user_id == self.user_id))
        return link is None or (link.last_sync_at is not None and link.last_sync_at >= since)

    # --- Yesterday ------------------------------------------------------------

    def missed(self, open_sessions: Iterable[PlanSession]) -> PlanSession | None:
        """The one of yesterday's open sessions to ask about, the hardest first; a race is never asked about."""
        yesterday = self.today - timedelta(days=1)
        rows = [row for row in open_sessions if row.day == yesterday and row.kind != planning.Kind.RACE]
        if not rows or self._entered(yesterday) or self._entered(self.today):
            return None
        trained = self._trained()
        if not trained or yesterday - trained[-1] > LATELY:
            return None
        if not self._imported(datetime.combine(self.today, time.min)):
            return None
        return min(rows, key=lambda row: (planning.Kind(row.kind) not in _HARD, -row.minutes, row.id))

    def move_to(self, missed: PlanSession, week: Iterable[PlanSession], profile: TrainingProfile) -> date | None:
        """The next day of the same week a missed session fits on: one to train on, still free, and for
        a hard session none beside another hard one. None: better left out."""
        monday = missed.day - timedelta(days=missed.day.weekday())
        rows = [row for row in week if row.id != missed.id and row.state != STATE_SKIPPED]
        taken = {row.day for row in rows}
        hard_days = {row.day for row in rows if planning.Kind(row.kind) in _HARD}
        hard = planning.Kind(missed.kind) in _HARD
        modality = planning.Modality(missed.modality)
        for day in (monday + timedelta(days=n) for n in sorted(profile.days)):
            if day < self.today or day in taken:
                continue
            if hard and hard_days & {day - timedelta(days=1), day + timedelta(days=1)}:
                continue
            sport = self.health.sports_on(day).get(modality, planning.FREE)
            if sport.possible and not (hard and sport.level is planning.Allowed.EASY):
                return day
        return None
