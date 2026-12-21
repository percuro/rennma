"""A ride as a Zwift workout file (.zwo). Zwift counts in shares of the FTP it knows itself.

There is no description of the format by Zwift. Elements and attributes follow the workouts that
come with Zwift, as collected in github.com/h4l/zwift-workout-file-reference.
"""

from __future__ import annotations

import unicodedata
from xml.etree import ElementTree as ET

from .. import text
from ..model import Modality
from ..rules import Rules
from ..steps import Role, Workout


def workout_file(workout: Workout, rules: Rules) -> bytes:
    session = workout.session
    if session.modality is not Modality.BIKE:
        raise ValueError("only rides go to Zwift")
    shares = rules["targets"]["power"]
    middle = {zone: round(sum(shares[zone]) / 2, 2) for zone in ("low", "mid", "high")}
    lowest, easy_top = shares["low"]

    root = ET.Element("workout_file")
    ET.SubElement(root, "author").text = "rennma"
    ET.SubElement(root, "name").text = plain(f"{session.day:%Y-%m-%d} {text.title(session)}")
    ET.SubElement(root, "description").text = "\n".join(text.lines(workout))
    ET.SubElement(root, "sportType").text = "bike"
    body = ET.SubElement(root, "workout")
    for block in workout.blocks:
        if block.repeat > 1:
            work, rest = block.steps
            ET.SubElement(
                body,
                "IntervalsT",
                Repeat=str(block.repeat),
                OnDuration=str(work.seconds),
                OffDuration=str(rest.seconds),
                OnPower=str(middle[work.target.zone.value]),
                OffPower=str(lowest),
            )
            continue
        for step in block.steps:
            seconds = str(step.seconds)
            if step.role is Role.WARMUP:
                ET.SubElement(body, "Warmup", Duration=seconds, PowerLow=str(lowest), PowerHigh=str(easy_top))
            elif step.role is Role.COOLDOWN:
                # PowerLow is where the ramp starts, also when it goes down
                ET.SubElement(body, "Cooldown", Duration=seconds, PowerLow=str(easy_top), PowerHigh=str(lowest))
            else:
                ET.SubElement(body, "SteadyState", Duration=seconds, Power=str(middle[step.target.zone.value]))
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def plain(value: str) -> str:
    """Letters, digits, spaces and hyphens only: Zwift does not sync titles with special characters reliably."""
    value = value.replace("×", "x").translate(str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"}))
    ascii_only = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return " ".join("".join(c if c.isalnum() or c in " -" else " " for c in ascii_only).split())
