"""What the watch fetches: the next sessions, the week and the goal, small enough for its memory.

One letter keys on purpose. The app and the watch face (folder watch/) read the same feed; the
workout files come one by one under /api/watch/workout/<id>.fit.
"""

from __future__ import annotations

import re
import zlib
from collections.abc import Collection, Sequence
from datetime import date, timedelta

from . import text
from .export import MAKERS
from .model import Goal, Kind, Modality, Session
from .steps import Workout

DAYS_AHEAD = 7
MOST_SESSIONS = 14
_WEEKDAYS = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")
_NAMES = {**text.MODALITIES, Modality.XC_CLASSIC: "Klassisch", Modality.XC_SKATE: "Skating"}


def short_title(session: Session) -> str:
    """For one line on a small round display: "Rad 3 × 10 min", "Laufen locker"."""
    name = _NAMES[session.modality]
    if session.kind is Kind.RACE:
        return "Rennen" if session.modality is Modality.OTHER else f"Rennen {name}"
    if session.reps:
        return f"{name} {session.reps} × {session.rep_minutes} min"
    return f"{name} {text.KINDS[session.kind]}" if session.kind in text.KINDS else name


def week_days(days: Collection[date], monday: date, done: Collection[date]) -> str:
    """Seven letters from Monday: x something was done, p something is planned, - rest."""
    week = [monday + timedelta(days=n) for n in range(7)]
    return "".join("x" if d in done else "p" if d in days else "-" for d in week)


def watch_feed(
    sessions: Sequence[tuple[str, Workout]],
    today: date,
    goal: Goal | None,
    week_planned_min: int,
    week_done_min: int | None = None,
    done_days: Collection[date] = (),
) -> dict:
    """The feed for today and the days after it.

    sessions: id and workout; the ids go into addresses. Those of the whole week belong in here, also
    the days gone by: the ring of the watch face shows the week. week_done_min: None as long as nothing is
    known about what was done.
    h changes if anything the watch keeps a file of changes; c is the same for one session.
    """
    end = today + timedelta(days=DAYS_AHEAD)
    chosen = sorted(
        ((uid, w) for uid, w in sessions if today <= w.session.day < end), key=lambda item: item[1].session.day
    )[:MOST_SESSIONS]
    rows = []
    for uid, workout in chosen:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", uid):
            raise ValueError(f"{uid!r} does not go into an address")
        session = workout.session
        has_file = bool(workout.blocks) and session.modality in MAKERS["garmin"].modalities
        rows.append(
            {
                "i": uid,
                "c": zlib.crc32(repr(workout).encode()) & 0x7FFFFFFF,
                "d": session.day.isoformat(),
                "w": f"{_WEEKDAYS[session.day.weekday()]} {session.day.day}.",
                "t": short_title(session),
                "m": session.minutes,
                "f": has_file,
            }
        )
    monday = today - timedelta(days=today.weekday())
    return {
        "v": 1,
        "h": zlib.crc32(repr([(r["i"], r["c"]) for r in rows if r["f"]]).encode()) & 0x7FFFFFFF,
        "from": today.isoformat(),
        "until": end.isoformat(),
        "goal": {"n": goal.name, "d": goal.day.isoformat()} if goal and goal.day >= today else None,
        "week": {
            "p": week_planned_min,
            "a": week_done_min,
            "m": monday.isoformat(),
            "d": week_days({w.session.day for _, w in sessions}, monday, done_days),
        },
        "s": rows,
    }
