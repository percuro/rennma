"""Activities as the rules of the day see them: which means of training it was, and whether it was hard."""

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from datetime import date
from statistics import median

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.models.garmin import GarminLink
from app.services import planning
from app.services.activity_groups import BIKE, RUN, STRENGTH, SWIM
from app.services.intensity import intensity
from app.services.plan_blocks import rules
from app.services.planning import Modality

# From this step of the scale of five on (services/intensity.py) an activity was hard
HARD_FROM = 3
# Fewer sessions of one sport say nothing about how long it usually is
_ENOUGH = 3

_OF_GROUP = {RUN: Modality.RUN, BIKE: Modality.BIKE, SWIM: Modality.SWIM, STRENGTH: Modality.STRENGTH}
# Who has only one of two in the profile means that one
_KIN = (
    frozenset({Modality.RUN, Modality.TRAIL}),
    frozenset({Modality.XC_CLASSIC, Modality.XC_SKATE}),
)


def modality_of(type_key: str, group: str, means: Sequence[Modality] = ()) -> Modality:
    """What an activity was. means: the sports of the profile; the nearest of kin counts if it is not among them."""
    if "skate_skiing" in type_key:
        found = Modality.XC_SKATE
    elif "cross_country_skiing" in type_key:
        found = Modality.XC_CLASSIC
    elif "trail" in type_key and group == RUN:
        found = Modality.TRAIL
    else:
        found = _OF_GROUP.get(group, Modality.OTHER)
    if found in means:
        return found
    return next((m for kin in _KIN if found in kin for m in means if m in kin), found)


def was_hard(activity: Activity, floors: Mapping[str, int] | None) -> bool:
    """The person's own rating decides; without one the time in the heart rate zones does."""
    if activity.exertion is not None:
        return activity.exertion >= rules()["exertion"]["hard_from"]
    found = intensity(activity.zones, activity.heart_rate, floors)
    return found is not None and found >= HARD_FROM


def trained(
    db: Session, user_id: int, start: date, end: date, means: Sequence[Modality] = ()
) -> list[planning.Trained]:
    """What was done on these days, both included, the oldest first."""
    floors = db.scalar(select(GarminLink.heart_zones).where(GarminLink.user_id == user_id))
    rows = db.scalars(
        select(Activity)
        .where(Activity.user_id == user_id, Activity.day >= start, Activity.day <= end)
        .order_by(Activity.started_local, Activity.id)
    )
    return [
        planning.Trained(
            day=row.day,
            modality=modality_of(row.type_key, row.group, means),
            minutes=round(row.seconds / 60),
            hard=was_hard(row, floors),
        )
        for row in rows
    ]


def usual_minutes(past: Sequence[planning.Trained]) -> dict[Modality, float]:
    """How long a session of a sport usually is, of those done often enough to say."""
    by_sport: dict[Modality, list[int]] = defaultdict(list)
    for t in past:
        by_sport[t.modality].append(t.minutes)
    return {modality: median(minutes) for modality, minutes in by_sport.items() if len(minutes) >= _ENOUGH}


def most_done(past: Sequence[planning.Trained]) -> list[Modality]:
    """The sports of the last weeks, the most frequent first: what stands in for a profile."""
    return [modality for modality, _ in Counter(t.modality for t in past).most_common()]
