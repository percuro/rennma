"""The five groups of sports, each with its own colour in the charts.

Garmin knows more than a hundred kinds of activity, sorted under parents. Decided on 20 December
2026: cycling, running (with cross-country skiing and trail running), swimming, strength, and
everything else together. The kind itself stays with the activity and names it.
"""

BIKE = "bike"
RUN = "run"
SWIM = "swim"
STRENGTH = "strength"
OTHER = "other"
GROUPS = (SWIM, BIKE, RUN, STRENGTH, OTHER)

# Garmin's numbers of the parents whose children all belong together
_PARENTS = {1: RUN, 2: BIKE, 26: SWIM}
_KINDS = {
    "running": RUN,
    "cycling": BIKE,
    "swimming": SWIM,
    "strength_training": STRENGTH,
    # Under winter sports at Garmin, beside downhill skiing
    "cross_country_skiing_ws": RUN,
    "skate_skiing_ws": RUN,
}


def group_of(type_key: str, parent_type_id: int | None) -> str:
    return _KINDS.get(type_key) or _PARENTS.get(parent_type_id or 0, OTHER)
