"""What a notification says, German and English.

The same words for everybody and on every day: a lock screen is read by others too, so nothing here
depends on a night, a form, an illness or a plan. What is behind it stands in the app.
"""

from app.config import APP_NAME

MORNING, EVENING, TEST = "morning", "evening", "test"

_TEXTS = {
    "de": {
        MORNING: ("Morgenbilanz", "Sieh nach, was heute passt."),
        EVENING: ("Abendbilanz", "Der Rückblick auf heute und der Ausblick auf morgen."),
        TEST: ("Test", f"Mitteilungen von {APP_NAME} kommen auf diesem Gerät an."),
    },
    "en": {
        MORNING: ("Morning balance", "See what suits today."),
        EVENING: ("Evening balance", "Looking back on today and ahead to tomorrow."),
        TEST: ("Test", f"Notifications from {APP_NAME} reach this device."),
    },
}


def payload_of(kind: str, locale: str) -> dict[str, str]:
    title, body = _TEXTS[locale][kind]
    # The tag: a new one takes the place of the one before instead of standing below it
    return {"title": title, "body": body, "tag": kind if kind == TEST else "balance", "url": "/"}
