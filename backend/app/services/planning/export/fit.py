"""A workout as a Garmin FIT workout file.

A small writer of its own, for this one kind of file: file_id, workout, workout_step. Layout and
values follow Garmin's public description of the FIT workout file (developer.garmin.com/fit).
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass
from datetime import UTC, datetime

from .. import text
from ..model import Modality
from ..steps import Role, Step, Workout
from ..targets import Measure

_EPOCH = datetime(1989, 12, 31, tzinfo=UTC)
_CRC = (0x0000, 0xCC01, 0xD801, 0x1400, 0xF001, 0x3C00, 0x2800, 0xE401,
        0xA001, 0x6C00, 0x7800, 0xB401, 0x5000, 0x9C01, 0x8801, 0x4400)  # fmt: skip

# field types: base type number and struct format; strings have a fixed room, see below
_ENUM, _U16, _U32, _U32Z, _STRING = (0x00, "B"), (0x84, "H"), (0x86, "I"), (0x8C, "I"), (0x07, "s")
_FILE_ID, _WORKOUT, _STEP = 0, 26, 27

_TIME, _REPEAT = 0, 6
_SPEED, _HEART_RATE, _OPEN, _POWER = 0, 1, 2, 4
_INTENSITY = {Role.STEADY: 0, Role.WARMUP: 2, Role.COOLDOWN: 3, Role.RECOVERY: 4, Role.WORK: 5}

RUNNING, CYCLING, CUSTOM = (1, None), (2, None), (0, None)
_POOL = (5, 17)
# Garmin lists no workouts for trail running or skiing; they go as running or as "custom"
SPORTS = {
    Modality.RUN: RUNNING,
    Modality.TRAIL: RUNNING,
    Modality.BIKE: CYCLING,
    Modality.SWIM: _POOL,
    Modality.XC_CLASSIC: CUSTOM,
    Modality.XC_SKATE: CUSTOM,
}
# Room for the texts, closing zero included; the same for every step, so all share one definition
_NAME_BYTES, _STEP_NAME_BYTES, _NOTE_BYTES = 60, 24, 120
_STRING_BYTES = {(_WORKOUT, 8): _NAME_BYTES, (_STEP, 0): _STEP_NAME_BYTES, (_STEP, 8): _NOTE_BYTES}


@dataclass(frozen=True)
class _Field:
    number: int
    kind: tuple[int, str]
    value: int | str | None


def workout_file(
    workout: Workout, created: datetime, *, pool_metres: float = 25.0, sport: tuple[int, int | None] | None = None
) -> bytes:
    """The bytes of the .fit file. sport overrides what the watch lists the workout under."""
    session = workout.session
    if not workout.blocks:
        raise ValueError("a workout without steps has no file")
    number, sub_sport = sport or SPORTS[session.modality]
    name = f"{session.day:%d.%m.} {text.title(session)}"
    steps = _steps(workout)
    stamp = int((created.astimezone(UTC) - _EPOCH).total_seconds())
    # Type, maker, product and serial number together must be unique on the watch
    serial = zlib.crc32(f"{name}|{session.day}|{session.minutes}|{stamp}".encode()) or 1

    head = [
        _Field(4, _ENUM, number),
        _Field(6, _U16, len(steps)),
        _Field(8, _STRING, _cut(name, _NAME_BYTES)),
        _Field(11, _ENUM, sub_sport),
    ]
    if session.modality is Modality.SWIM:
        head += [_Field(14, _U16, round(pool_metres * 100)), _Field(15, _ENUM, 0)]
    file_id = [
        _Field(0, _ENUM, 5),
        _Field(1, _U16, 255),
        _Field(2, _U16, 0),
        _Field(3, _U32Z, serial),
        _Field(4, _U32, stamp),
    ]
    writer = _Writer()
    writer.message(_FILE_ID, file_id)
    writer.message(_WORKOUT, head)
    for step in steps:
        writer.message(_STEP, step)
    return writer.finish()


def _steps(workout: Workout) -> list[list[_Field]]:
    out: list[list[_Field]] = []
    for block in workout.blocks:
        first = len(out)
        out += [_step(first + i, step, workout.session.modality) for i, step in enumerate(block.steps)]
        if block.repeat > 1:
            # "Go back to step `first` until the block was done `repeat` times"
            out.append(
                [
                    _Field(254, _U16, len(out)),
                    _Field(1, _ENUM, _REPEAT),
                    _Field(2, _U32, first),
                    _Field(3, _ENUM, _OPEN),
                    _Field(4, _U32, block.repeat),
                ]
            )
    return out


def _step(index: int, step: Step, modality: Modality) -> list[_Field]:
    kind, low, high = _OPEN, 0, 0
    # No alarm while warming up, pausing or cooling down, and none in the water, where the field means the stroke
    if step.role in (Role.STEADY, Role.WORK) and modality is not Modality.SWIM:
        aim = step.target
        if aim.main is Measure.POWER and aim.power:
            kind, low, high = _POWER, 1000 + round(aim.power.low), 1000 + round(aim.power.high)
        elif aim.main is Measure.PACE and aim.speed:
            kind, low, high = _SPEED, round(aim.speed.low * 1000), round(aim.speed.high * 1000)
        elif aim.main is Measure.HEART_RATE and aim.heart_rate:
            kind, low, high = _HEART_RATE, 100 + round(aim.heart_rate.low), 100 + round(aim.heart_rate.high)
    return [
        _Field(254, _U16, index),
        _Field(0, _STRING, _cut(text.step_name(step, modality), _STEP_NAME_BYTES)),
        _Field(1, _ENUM, _TIME),
        _Field(2, _U32, step.seconds * 1000),
        _Field(3, _ENUM, kind),
        _Field(4, _U32, 0),
        _Field(5, _U32, low),
        _Field(6, _U32, high),
        _Field(7, _ENUM, _INTENSITY[step.role]),
        _Field(8, _STRING, _cut(text.target_text(step.target, modality), _NOTE_BYTES)),
    ]


def _cut(value: str, limit: int) -> str:
    """At most `limit` bytes with the closing zero, never cutting through a character."""
    return value.encode()[: limit - 1].decode(errors="ignore")


class _Writer:
    def __init__(self) -> None:
        self.data = bytearray()
        self.defined: bytes | None = None

    def message(self, number: int, given: list[_Field]) -> None:
        shape, body = bytearray(), bytearray()
        used = [f for f in given if f.value is not None]
        for f in used:
            base, code = f.kind
            size = _STRING_BYTES[number, f.number] if code == "s" else ""
            packed = struct.pack(f"<{size}{code}", f.value.encode() if isinstance(f.value, str) else f.value)
            shape += bytes((f.number, len(packed), base))
            body += packed
        definition = struct.pack("<BBBHB", 0x40, 0, 0, number, len(used)) + shape
        if definition != self.defined:
            self.data += definition
            self.defined = definition
        self.data += b"\0" + body

    def finish(self) -> bytes:
        header = struct.pack("<BBHI4s", 14, 0x10, 2100, len(self.data), b".FIT")
        whole = header + struct.pack("<H", crc(header)) + self.data
        return bytes(whole + struct.pack("<H", crc(whole)))


def crc(data: bytes) -> int:
    value = 0
    for byte in data:
        for nibble in (byte & 0xF, byte >> 4):
            value = (value >> 4) ^ _CRC[value & 0xF] ^ _CRC[nibble]
    return value
