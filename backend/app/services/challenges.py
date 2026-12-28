"""The ready challenges: small things of a day, in both languages.

Nothing here claims to make anybody healthier or faster; the rule book says what the choice of three
rests on (rule "challenge_choice"). Three of them Garmin checks, the others are ticked by hand; what is
to be done several times is counted over the day.
"""

from dataclasses import dataclass

EVERYDAY, RECOVERY, HABIT = "everyday", "recovery", "habit"
TOPICS = (EVERYDAY, RECOVERY, HABIT)
STEPS, FLOORS, SLEEP = "steps", "floors", "sleep"


@dataclass(frozen=True)
class Ready:
    key: str
    topic: str
    de: str
    en: str
    measure: str | None = None
    # How often on the day
    times: int = 1


READY = (
    Ready(STEPS, EVERYDAY, "Geh heute {target} Schritte.", "Walk {target} steps today.", STEPS),
    Ready(FLOORS, EVERYDAY, "Steig heute {target} Stockwerke.", "Climb {target} floors today.", FLOORS),
    Ready(
        "walk_after_meal", EVERYDAY, "Geh nach dem Essen 10 Minuten spazieren.", "Go for a 10-minute walk after a meal."
    ),
    Ready(
        "short_way",
        EVERYDAY,
        "Leg einen Weg zu Fuß oder mit dem Rad zurück statt mit dem Auto.",
        "Walk or cycle somewhere instead of driving.",
    ),
    Ready("stand_up", EVERYDAY, "Steh jede Stunde einmal auf.", "Stand up once every hour.", times=8),
    Ready(SLEEP, RECOVERY, "Schlaf heute Nacht mindestens {target}.", "Sleep at least {target} tonight.", SLEEP),
    Ready("breathe", RECOVERY, "Atme 5 Minuten lang ruhig und langsam.", "Breathe calmly and slowly for 5 minutes."),
    Ready(
        "screen_off",
        RECOVERY,
        "Leg das Handy eine Stunde vor dem Schlafen weg.",
        "Put your phone away an hour before bed.",
    ),
    Ready(
        "daylight",
        RECOVERY,
        "Verbring am Vormittag 10 Minuten im Tageslicht.",
        "Spend 10 minutes in daylight before noon.",
    ),
    Ready("ten_quiet", RECOVERY, "Nimm dir 10 Minuten Ruhe, ohne Handy.", "Take 10 quiet minutes without your phone."),
    Ready(
        "drink", HABIT, "Trink zu jeder Mahlzeit ein Glas Wasser.", "Drink a glass of water with every meal.", times=3
    ),
    Ready("vegetables", HABIT, "Iss heute zweimal Gemüse.", "Eat vegetables twice today.", times=2),
    Ready("fruit", HABIT, "Iss heute ein Stück Obst.", "Eat a piece of fruit today."),
    Ready("no_alcohol", HABIT, "Trink heute keinen Alkohol.", "Drink no alcohol today."),
    Ready("no_late_caffeine", HABIT, "Trink nach 14 Uhr keinen Kaffee mehr.", "No coffee after 2 pm."),
)
BY_KEY = {ready.key: ready for ready in READY}


def _amount(measure: str, target: int, lang: str) -> str:
    if measure == SLEEP:
        hours = f"{target / 3600:.1f}".removesuffix(".0")
        return f"{hours} hours" if lang == "en" else f"{hours.replace('.', ',')} Stunden"
    text = f"{target:,}"
    return text if lang == "en" else text.replace(",", ".")


def text_of(key: str, target: int | None, lang: str) -> str:
    """target None: as it stands in the settings, without a number."""
    ready = BY_KEY[key]
    text = ready.en if lang == "en" else ready.de
    if ready.measure is None:
        return text
    if target is not None:
        return text.format(target=_amount(ready.measure, target, lang))
    return _PLAIN[ready.measure][lang == "en"]


# In the settings, where there is no target yet
_PLAIN = {
    STEPS: ("Etwas mehr Schritte als sonst", "A few more steps than usual"),
    FLOORS: ("Etwas mehr Stockwerke als sonst", "A few more floors than usual"),
    SLEEP: ("Genug Schlaf in der nächsten Nacht", "Enough sleep the following night"),
}
