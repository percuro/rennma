"""Workouts as files for a watch, a bike computer or a trainer app, by maker.

A maker is offered a file only if its own help pages say that files can be put on by hand (read on
21.12.2026). The others are listed with the reason, so the interface can say so.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from ..model import Modality
from ..rules import Rules
from ..steps import Workout
from . import fit, zwo

_ALL = frozenset(fit.SPORTS)
_RIDES = frozenset({Modality.BIKE})


@dataclass(frozen=True)
class Maker:
    """format: "fit", "zwo" or None if there is no way in for a file. how: what to do with it, or why there is none.

    tested: whether a file was seen to work on a real device.
    """

    key: str
    label: str
    format: str | None
    modalities: frozenset[Modality]
    how: str
    source: str
    tested: bool = False


MAKERS = {
    m.key: m
    for m in (
        Maker(
            "garmin", "Garmin", "fit", _ALL,
            "Uhr per USB anschließen, Datei in den Ordner GARMIN/NewFiles kopieren, Uhr trennen. "
            "Danach auf der Uhr: Aktivität wählen, Menü, Training, Meine Workouts.",
            "https://developer.garmin.com/fit/cookbook/encoding-workout-files/",
        ),
        Maker(
            "wahoo", "Wahoo (ACE, BOLT 3, ROAM 3)", "fit", _RIDES,
            "USB-Zugriff in der Wahoo-App einschalten, Datei in den Ordner plans kopieren.",
            "https://support.wahoofitness.com/hc/en-us/articles/28544587410450",
        ),
        Maker(
            "zwift", "Zwift", "zwo", _RIDES,
            "Am Rechner in Dokumente/Zwift/Workouts/<Zwift-ID> kopieren und Zwift neu starten.",
            "https://support.zwift.com/en_us/custom-workouts-ryGOTVEPs",
        ),
        Maker(
            "other", "Anderes Gerät (FIT)", "fit", _ALL,
            "Allgemeine FIT-Workout-Datei; ob das Gerät sie annimmt, steht in seiner Anleitung.",
            "https://developer.garmin.com/fit/file-types/workout/",
        ),
        Maker(
            "coros", "Coros", None, frozenset(),
            "In den Hilfeseiten steht kein Import von Workout-Dateien, nur von fertigen Aktivitäten.",
            "https://support.coros.com/hc/en-us/articles/360040256971",
        ),
        Maker(
            "polar", "Polar", None, frozenset(),
            "In den Hilfeseiten steht kein Import von Workout-Dateien; geplante Einheiten kommen über TrainingPeaks.",
            "https://support.polar.com/en/manage-favorites-and-training-targets-in-polar-flow",
        ),
        Maker(
            "suunto", "Suunto", None, frozenset(),
            "In den Hilfeseiten steht kein Import von Workout-Dateien; Einheiten entstehen in der Suunto-App oder "
            "kommen von Partnern wie TrainingPeaks.",
            "https://www.suunto.com/Support/faq-articles/suunto-app/how-can-i-create-structured-workouts-with-suunto-app/",
        ),
    )
}  # fmt: skip


class ExportError(ValueError):
    pass


@dataclass(frozen=True)
class ExportFile:
    name: str
    media_type: str
    data: bytes


def export_workout(
    workout: Workout, maker: str, created: datetime, rules: Rules, pool_metres: float = 25.0
) -> ExportFile:
    """The file for one session. ExportError if the maker takes none, or none for this sport."""
    if maker not in MAKERS:
        raise ExportError(f"unknown maker: {maker}")
    entry, session = MAKERS[maker], workout.session
    if entry.format is None or session.modality not in entry.modalities or not workout.blocks:
        raise ExportError(f"no file for {session.modality.value} on {maker}")
    stem = f"{session.day:%Y-%m-%d}-{session.modality.value}-{session.kind.value}"
    if entry.format == "zwo":
        return ExportFile(f"{stem}.zwo", "application/xml", zwo.workout_file(workout, rules))
    data = fit.workout_file(workout, created, pool_metres=pool_metres)
    return ExportFile(f"{stem}.fit", "application/vnd.ant.fit", data)
