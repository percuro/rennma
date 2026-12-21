"""Workout files. The FIT bytes are read back with a small reader written from Garmin's description.

Garmin's own decoder is not part of the project (its licence limits passing it on); how to check
with it is in the README.
"""

from __future__ import annotations

import struct
import unittest
from datetime import UTC, date, datetime
from xml.etree import ElementTree as ET

from app.services.planning import (
    MAKERS,
    ExportError,
    Kind,
    Modality,
    Rules,
    Session,
    Threshold,
    Thresholds,
    Zones,
    build_workout,
    export_workout,
    text,
)
from app.services.planning.export import fit, zwo
from tests.planning_examples import EXAMPLES, walk

DAY = date(2027, 1, 12)
NOW = datetime(2027, 1, 10, 18, 0, tzinfo=UTC)
KNOWN = Thresholds(
    heart_rate=Threshold(170),
    max_heart_rate=190,
    run_speed=Threshold(3.5, DAY),
    swim_speed=Threshold(1.0, DAY),
    power=Threshold(250, DAY),
)


def read_fit(data: bytes) -> list[tuple[int, dict[int, object]]]:
    """Messages as (number, {field: value})."""
    size, _, _, body, magic = struct.unpack_from("<BBHI4s", data)
    assert magic == b".FIT" and size == 14 and len(data) == size + body + 2
    assert fit.crc(data) == 0 and fit.crc(data[:14]) == 0
    codes = {0x00: "B", 0x84: "H", 0x86: "I", 0x8C: "I"}
    at, end, defined, out = size, size + body, {}, []
    while at < end:
        head, at = data[at], at + 1
        if head & 0x40:
            _, order, number, count = struct.unpack_from("<BBHB", data, at)
            assert order == 0
            at += 5
            defined[head & 0xF] = number, [tuple(data[at + 3 * i : at + 3 * i + 3]) for i in range(count)]
            at += 3 * count
            continue
        number, shape = defined[head]
        values = {}
        for field, length, base in shape:
            raw, at = data[at : at + length], at + length
            values[field] = raw.split(b"\0")[0].decode() if base == 7 else struct.unpack(f"<{codes[base]}", raw)[0]
        out.append((number, values))
    return out


def session(modality: Modality, kind: Kind, minutes: int, reps: int = 0, rep: int = 0, indoor: bool = False) -> Session:
    return Session(DAY, modality, kind, minutes, Zones(low=minutes), reps=reps, rep_minutes=rep, indoor=indoor)


class FitTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rules = Rules.load()

    def read(self, planned: Session, known: Thresholds = KNOWN):
        return read_fit(export_workout(build_workout(planned, known, self.rules), "garmin", NOW, self.rules).data)

    def test_checksum_against_a_known_value(self) -> None:
        # CRC-16/ARC of "123456789" is published as BB3D
        self.assertEqual(fit.crc(b"123456789"), 0xBB3D)

    def test_run_intervals(self) -> None:
        (n0, file_id), (n1, head), *steps = self.read(session(Modality.RUN, Kind.INTERVALS, 55, 5, 4))
        self.assertEqual((n0, n1, {n for n, _ in steps}), (0, 26, {27}))
        self.assertEqual((file_id[0], file_id[1]), (5, 255))
        self.assertEqual((head[4], head[6], head[8]), (1, 5, "12.01. Laufen: Intervalle 5 × 4 min"))
        warmup, work, rest, repeat, cooldown = (s for _, s in steps)
        self.assertEqual([s[254] for _, s in steps], [0, 1, 2, 3, 4])
        self.assertEqual((warmup[2], warmup[3], warmup[7]), (900_000, 2, 2))
        # 102 to 110 % of 3.5 m/s, in millimetres a second
        self.assertEqual((work[2], work[3], work[4], work[5], work[6], work[7]), (240_000, 0, 0, 3570, 3850, 5))
        self.assertEqual((rest[2], rest[3], rest[7]), (120_000, 2, 4))
        self.assertEqual((repeat[1], repeat[2], repeat[3], repeat[4]), (6, 1, 2, 5))
        self.assertEqual(cooldown[7], 3)

    def test_heart_rate_is_shifted_by_100_and_watts_by_1000(self) -> None:
        easy = self.read(session(Modality.RUN, Kind.EASY, 45))[2][1]
        self.assertEqual((easy[3], easy[5], easy[6]), (1, 100 + 119, 100 + 153))
        ride = self.read(session(Modality.BIKE, Kind.THRESHOLD, 60, 3, 10, indoor=True))[3][1]
        self.assertEqual((ride[3], ride[5], ride[6]), (4, 1000 + 212, 1000 + 238))

    def test_no_alarm_where_heart_rate_only_lags(self) -> None:
        work = self.read(session(Modality.XC_SKATE, Kind.INTERVALS, 55, 5, 4))[3][1]
        self.assertEqual((work[3], work[5], work[6]), (2, 0, 0))
        self.assertIn("Puls gegen Ende über 170", work[8])

    def test_pool_swim(self) -> None:
        workout = build_workout(session(Modality.SWIM, Kind.THRESHOLD, 45, 3, 8), KNOWN, self.rules)
        messages = read_fit(export_workout(workout, "garmin", NOW, self.rules, pool_metres=50).data)
        head = messages[1][1]
        self.assertEqual((head[4], head[11], head[14], head[15]), (5, 17, 5000, 0))
        self.assertTrue(all(m[3] == 2 for _, m in messages[2:]))

    def test_texts_fit_their_room(self) -> None:
        self.assertEqual(fit._cut("ä" * 20, 10), "ä" * 4)
        for example in EXAMPLES.values():
            for planned in (s for p in walk(example, self.rules)[:12] for s in p.sessions if s.kind != "strength"):
                _, head, *steps = self.read(planned)
                self.assertEqual(head[1][8], f"{planned.day:%d.%m.} {text.title(planned)}")
                self.assertEqual(head[1][6], len(steps))
                notes = [s[8] for _, s in steps if 8 in s]
                self.assertTrue(all("von 10" in n for n in notes), notes)

    def test_two_workouts_differ_in_their_serial_number(self) -> None:
        one, two = (self.read(session(Modality.RUN, Kind.EASY, m))[0][1][3] for m in (45, 50))
        self.assertNotEqual(one, two)


class ZwiftTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rules = Rules.load()

    def test_intervals(self) -> None:
        planned = session(Modality.BIKE, Kind.INTERVALS, 55, 5, 4, indoor=True)
        file = export_workout(build_workout(planned, Thresholds(), self.rules), "zwift", NOW, self.rules)
        self.assertEqual(file.name, "2027-01-12-bike-intervals.zwo")
        root = ET.fromstring(file.data)
        self.assertEqual((root.tag, root.findtext("sportType")), ("workout_file", "bike"))
        self.assertEqual(root.findtext("name"), "2027-01-12 Rad indoor Intervalle 5 x 4 min")
        warmup, main, cooldown = root.find("workout")
        self.assertEqual((warmup.tag, main.tag, cooldown.tag), ("Warmup", "IntervalsT", "Cooldown"))
        self.assertEqual((main.get("Repeat"), main.get("OnDuration"), main.get("OffDuration")), ("5", "240", "120"))
        self.assertTrue(1.05 <= float(main.get("OnPower")) <= 1.20)
        self.assertLess(float(main.get("OffPower")), 0.76)
        self.assertGreater(float(cooldown.get("PowerLow")), float(cooldown.get("PowerHigh")))

    def test_easy_ride_is_one_block(self) -> None:
        workout = build_workout(session(Modality.BIKE, Kind.EASY, 75), Thresholds(), self.rules)
        (only,) = ET.fromstring(zwo.workout_file(workout, self.rules)).find("workout")
        self.assertEqual((only.tag, only.get("Duration")), ("SteadyState", "4500"))

    def test_titles_are_plain(self) -> None:
        self.assertEqual(zwo.plain("Übung: 5 × 4 (größer)"), "Ubung 5 x 4 groesser")


class MakerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rules = Rules.load()

    def test_who_takes_what(self) -> None:
        for maker in MAKERS.values():
            self.assertTrue(maker.how and maker.source.startswith("https://"), maker.key)
            for modality in Modality:
                kind = Kind.STRENGTH if modality is Modality.STRENGTH else Kind.EASY
                workout = build_workout(session(modality, kind, 60), KNOWN, self.rules)
                if modality in maker.modalities:
                    self.assertTrue(export_workout(workout, maker.key, NOW, self.rules).data)
                else:
                    with self.assertRaises(ExportError):
                        export_workout(workout, maker.key, NOW, self.rules)

    def test_unknown_maker(self) -> None:
        with self.assertRaises(ExportError):
            export_workout(
                build_workout(session(Modality.RUN, Kind.EASY, 45), KNOWN, self.rules), "casio", NOW, self.rules
            )


if __name__ == "__main__":
    unittest.main()
