#!/usr/bin/env python3
"""Write a few workout files and a calendar to try on the real devices.

    python3 scripts/sample_workouts.py            → ~/.cache/rennma/workouts/

Uses the thresholds Garmin gave during the probe (~/.cache/rennma/probe/raw), if they are there. The
files hold them, so they stay outside the project folder.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.planning import (  # noqa: E402
    Entry,
    Kind,
    Modality,
    Rules,
    Session,
    Thresholds,
    Zones,
    build_workout,
    calendar,
    export_workout,
    text,
    thresholds_from_garmin,
)
from app.services.planning.export import fit  # noqa: E402

CACHE = Path.home() / ".cache" / "rennma"


def known() -> Thresholds:
    raw = CACHE / "probe" / "raw"
    try:
        zones = json.loads((raw / "heart-rate-zones.json").read_text())
    except FileNotFoundError:
        print("Keine Garmin-Werte gefunden: Die Dateien enthalten nur den Eindruck als Ziel.")
        return Thresholds()
    ftp, day = None, None
    if (raw / "activity.json").exists():
        ride = json.loads((raw / "activity.json").read_text())
        summary = ride.get("summaryDTO") or ride
        ftp = summary.get("functionalThresholdPower")
        day = date.fromisoformat(summary["startTimeLocal"][:10]) if summary.get("startTimeLocal") else None
    return thresholds_from_garmin(zones[0] if zones else None, ftp, day)


def main() -> None:
    rules, thresholds = Rules.load(), known()
    now, tomorrow = datetime.now(UTC), date.today() + timedelta(days=1)

    def workout(modality: Modality, kind: Kind, minutes: int, reps: int, rep: int, indoor: bool = False):
        work = reps * rep
        zones = Zones(low=minutes - work, high=work) if kind is Kind.INTERVALS else Zones(low=minutes - work, mid=work)
        planned = Session(tomorrow, modality, kind, minutes, zones, reps=reps, rep_minutes=rep, indoor=indoor)
        return build_workout(planned, thresholds, rules)

    run = workout(Modality.RUN, Kind.INTERVALS, 55, 5, 4)
    ride = workout(Modality.BIKE, Kind.THRESHOLD, 60, 3, 10, indoor=True)
    ski = workout(Modality.XC_SKATE, Kind.THRESHOLD, 60, 3, 10)
    swim = workout(Modality.SWIM, Kind.THRESHOLD, 45, 4, 4)
    out = CACHE / "workouts"
    out.mkdir(parents=True, exist_ok=True)
    out.chmod(0o700)
    files = {
        "1-lauf-intervalle.fit": export_workout(run, "garmin", now, rules).data,
        "2-rad-indoor-schwelle.fit": export_workout(ride, "garmin", now, rules).data,
        # Skiing is not in Garmin's list of workout sports: one of these two ways should show up on the watch
        "3-langlauf-als-custom.fit": export_workout(ski, "garmin", now, rules).data,
        "4-langlauf-als-laufen.fit": fit.workout_file(ski, now + timedelta(seconds=1), sport=fit.RUNNING),
        # The Connect IQ simulator refuses every swimming workout; does the watch?
        "5-schwimmen.fit": export_workout(swim, "garmin", now, rules).data,
        "rad-indoor-schwelle.zwo": export_workout(ride, "zwift", now, rules).data,
        "training.ics": calendar(
            [Entry(f"sample-{n}@rennma", w, now) for n, w in enumerate((run, ride, ski))], "rennma Probe"
        ).encode(),
    }
    for name, data in files.items():
        (out / name).write_bytes(data)
        print(f"{out / name}  {len(data)} Byte")
    aims = {text.title(w.session): w.blocks[1].steps[0].target.main.value for w in (run, ride, ski)}
    print("Hauptziel der Belastung:", ", ".join(f"{k} = {v}" for k, v in aims.items()))


if __name__ == "__main__":
    main()
