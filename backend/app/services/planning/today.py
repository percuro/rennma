"""What to do with today's session, given how the athlete is. A suggestion; the plan stays as it is."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from statistics import fmean, pstdev

from .model import Kind, Modality, Readiness, Session, Suggestion, WeekPlan, Zones
from .rules import Rules


def hrv_range(nights: Sequence[float], rules: Rules) -> tuple[float, float] | None:
    """The athlete's own normal range from the nightly values of the last weeks; None while there are too few."""
    today = rules["today"]
    if len(nights) < today["hrv_baseline_days"] // 2:
        return None
    mean, spread = fmean(nights), pstdev(nights)
    return mean - today["hrv_band_sd"] * spread, mean + today["hrv_band_sd"] * spread


def suggest_today(plan: WeekPlan, day: date, readiness: Readiness, rules: Rules) -> Suggestion:
    """Keep the session, do it easier, or rest.

    The athlete's own impression comes first. A low HRV alone changes nothing if they feel good; it
    turns a hard session into an easy one only if the impression is middling or missing.
    """
    rule = rules["today"]["rule"]
    sessions = [s for s in plan.sessions if s.day == day and s.kind is not Kind.STRENGTH]
    if not sessions:
        return Suggestion(action="none")
    session = next((s for s in sessions if s.hard), sessions[0])

    feeling = readiness.feeling
    low = rules["today"]["feeling_low"]
    hrv_low = (
        readiness.hrv_week_mean is not None
        and readiness.hrv_range is not None
        and readiness.hrv_week_mean < readiness.hrv_range[0]
    )
    notes = []
    if readiness.hrv_range is None:
        notes.append("hrv_no_baseline")

    if feeling is not None and feeling <= 1:
        return Suggestion("rest", session, None, (rule,), tuple(notes + ["feeling_very_low"]))
    if session.kind is Kind.RACE:
        # Nobody runs a race a little easier on advice: it is the athlete's call
        return Suggestion("keep", session, None, (), tuple(notes))
    if not session.hard:
        if feeling is not None and feeling <= low:
            notes.append("feeling_low_easy_day")
        return Suggestion("keep", session, None, (rule,) if notes else (), tuple(notes))

    if feeling is not None and feeling <= low:
        return Suggestion("easier", session, _easy(session, rules), (rule,), tuple(notes + ["feeling_low"]))
    if hrv_low and (feeling is None or feeling < rules["today"]["feeling_good"]):
        note = "hrv_low_feeling_missing" if feeling is None else "hrv_low_feeling_middling"
        return Suggestion("easier", session, _easy(session, rules), (rule,), tuple(notes + [note]))
    if hrv_low:
        notes.append("hrv_low_feeling_good")
    return Suggestion("keep", session, None, (rule,) if notes else (), tuple(notes))


def _easy(session: Session, rules: Rules) -> Session:
    """The same sport, easy, and no longer than an ordinary easy session."""
    typical = (
        rules.modality(session.modality)["typical"] if session.modality is not Modality.STRENGTH else session.minutes
    )
    minutes = min(session.minutes, typical)
    return Session(
        day=session.day,
        modality=session.modality,
        kind=Kind.EASY,
        minutes=minutes,
        zones=Zones(low=minutes),
        discipline=session.discipline,
        why=(rules["today"]["rule"], "tid_mostly_low"),
        indoor=session.indoor,
    )
