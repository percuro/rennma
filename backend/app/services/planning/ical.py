"""Sessions as an iCalendar feed (RFC 5545): one all-day entry each, since the plan knows days, not hours.

The uid ties an entry to its session. It is given when the week is made and stays when the session
is moved; a subscribed calendar then moves the entry instead of showing it twice.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from . import text
from .model import WeekPlan
from .steps import Workout


@dataclass(frozen=True)
class Entry:
    """uid: unique for good. changed: when the session was last made or moved."""

    uid: str
    workout: Workout
    changed: datetime


def session_uids(plan: WeekPlan, plan_id: str) -> list[str]:
    """One uid per session of a freshly made week, in its order. Made once and stored; never made again after a move."""
    count: dict[str, int] = {}
    out = []
    for session in plan.sessions:
        key = f"{plan.frame.start:%Y%m%d}-{session.modality.value}-{session.kind.value}"
        count[key] = count.get(key, 0) + 1
        out.append(f"{plan_id}-{key}-{count[key]}@rennma")
    return out


def calendar(entries: Iterable[Entry], name: str = "Training", lang: str = "de") -> str:
    out = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//rennma//Trainingsplan//DE",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{_escape(name)}",
    ]
    seen: set[str] = set()
    for entry in entries:
        if entry.uid in seen:
            raise ValueError(f"uid {entry.uid} is there twice")
        seen.add(entry.uid)
        if entry.changed.tzinfo is None:
            raise ValueError("changed needs a time zone")
        stamp = f"{entry.changed.astimezone(UTC):%Y%m%dT%H%M%SZ}"
        session = entry.workout.session
        out += [
            "BEGIN:VEVENT",
            f"UID:{_escape(entry.uid)}",
            f"DTSTAMP:{stamp}",
            f"LAST-MODIFIED:{stamp}",
            f"DTSTART;VALUE=DATE:{session.day:%Y%m%d}",
            f"DTEND;VALUE=DATE:{session.day + timedelta(days=1):%Y%m%d}",
            f"SUMMARY:{_escape(f'{text.title(session, lang)} ({text.duration(session.minutes * 60)})')}",
            f"DESCRIPTION:{_escape(chr(10).join(text.lines(entry.workout, lang)))}",
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ]
    out.append("END:VCALENDAR")
    return "".join(f"{_fold(line)}\r\n" for line in out)


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line: str) -> str:
    """At most 75 octets a line, never cutting through a character; what follows starts with a space."""
    parts, part, size = [], "", 0
    for char in line:
        width = len(char.encode())
        if size + width > 75:
            parts.append(part)
            part, size = " ", 1
        part += char
        size += width
    return "\r\n".join([*parts, part])
