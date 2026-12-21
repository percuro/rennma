"""Planned against done: which activity a session of the plan was done with.

By day and group of sports, nothing else: Garmin does not know the plan. With several of a kind on
one day the longest goes with the longest. An activity counts for one session at most. This is worked
out on reading and never stored, so an activity that arrives late, changes or disappears is right by itself.
"""

from collections import defaultdict
from collections.abc import Iterable
from datetime import date

from app.models.activity import Activity
from app.models.plan import STATE_DONE, STATE_SKIPPED, PlanSession


def match(sessions: Iterable[PlanSession], activities: Iterable[Activity]) -> dict[int, Activity]:
    """The activity of every session (by its id) that has one."""
    done: dict[tuple[date, str], list[Activity]] = defaultdict(list)
    for activity in sorted(activities, key=lambda a: (-a.seconds, a.id)):
        done[activity.day, activity.group].append(activity)
    out: dict[int, Activity] = {}
    for session in sorted(sessions, key=lambda s: (-s.minutes, s.id)):
        waiting = done[session.day, session.group]
        if session.state != STATE_SKIPPED and waiting:
            out[session.id] = waiting.pop(0)
    return out


def is_done(session: PlanSession, matched: dict[int, Activity]) -> bool:
    return session.state == STATE_DONE or session.id in matched


def state_of(session: PlanSession, matched: dict[int, Activity], today: date) -> str:
    if session.state == STATE_SKIPPED:
        return "skipped"
    if is_done(session, matched):
        return "done"
    return "missed" if session.day < today else "planned"
