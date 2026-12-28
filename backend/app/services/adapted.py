"""What the balance of a day made of a planned session, kept so that it can be taken back.

It stands in PlanSession.adaptation: {"action", "on": the day it was said, "before": the fields that
changed, as they were, "with": the session it changed places with}. Never why: the plan is stored in
the clear, and an illness or an injury is only written down sealed (app/services/health_service.py).
"""

from datetime import date

from app.models.plan import PlanSession
from app.services import planning
from app.services.plan_blocks import GROUP_OF

EASIER, MOVED, REPLACED, SKIPPED, KEPT = "easier", "moved", "replaced", "skipped", "kept"
# All a softened session says about itself: most of the training is easy
WHY = "tid_mostly_low"


def content(session: planning.Session) -> dict:
    """What a session of the rule book is in the columns of a stored one, without its day."""
    return {
        "modality": session.modality.value,
        "group": GROUP_OF[session.modality],
        "kind": session.kind.value,
        "name": session.name or None,
        "minutes": session.minutes,
        "discipline": session.discipline.value if session.discipline else None,
        "zone_low": session.zones.low,
        "zone_mid": session.zones.mid,
        "zone_high": session.zones.high,
        "reps": session.reps,
        "rep_minutes": session.rep_minutes,
        "indoor": session.indoor,
        "tags": list(session.tags),
        "why": list(session.why),
    }


def to_session(row: PlanSession) -> planning.Session:
    return planning.Session(
        day=row.day,
        modality=planning.Modality(row.modality),
        kind=planning.Kind(row.kind),
        minutes=row.minutes,
        zones=planning.Zones(row.zone_low, row.zone_mid, row.zone_high),
        discipline=planning.Discipline(row.discipline) if row.discipline else None,
        reps=row.reps,
        rep_minutes=row.rep_minutes,
        tags=tuple(row.tags),
        why=tuple(row.why),
        indoor=row.indoor,
        name=row.name or "",
    )


def origin(row: PlanSession) -> tuple[str, str]:
    """The sport and the kind it was planned as."""
    before = (row.adaptation or {}).get("before", {})
    return before.get("modality", row.modality), before.get("kind", row.kind)


def note(row: PlanSession, action: str, on: date, before: dict, other: PlanSession | None = None) -> None:
    row.adaptation = {
        "action": action,
        "on": on.isoformat(),
        "before": before,
        "with": other.id if other is not None else None,
    }


def partner(row: PlanSession) -> PlanSession | None:
    """The session it changed places with; both lie in the same week."""
    other = (row.adaptation or {}).get("with")
    return next((session for session in row.week.sessions if session.id == other), None) if other else None


def forget(row: PlanSession, action: str) -> None:
    """The person did something else with it by hand: from now on this is how it is."""
    if row.adaptation is None or row.adaptation["action"] != action:
        return
    other = partner(row)
    for session in (row, other):
        if session is not None:
            session.adaptation = None


def told(row: PlanSession) -> dict:
    """What was made of it, and what it was before."""
    known = row.adaptation
    before = known["before"]
    return {
        "action": known["action"],
        "modality": before.get("modality", row.modality),
        "kind": before.get("kind", row.kind),
        "minutes": before.get("minutes", row.minutes),
        "day": date.fromisoformat(before["day"]) if "day" in before else row.day,
    }


def can_undo(row: PlanSession, done: bool, today: date) -> bool:
    if row.adaptation is None or done or row.day < today:
        return False
    # What changed places goes back only while both days are still ahead
    return row.adaptation["action"] != MOVED or told(row)["day"] >= today
