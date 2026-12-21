"""The calendar feed: well-formed, and a moved session stays the same entry."""

from __future__ import annotations

import re
import unittest
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

from app.services.planning import Entry, Rules, Thresholds, build_workout, calendar, session_uids
from app.services.planning.ical import _fold
from tests.planning_examples import EXAMPLES, walk

NOW = datetime(2026, 12, 20, 18, 0, tzinfo=UTC)


def unfold(feed: str) -> list[str]:
    return feed.replace("\r\n ", "").split("\r\n")


class CalendarTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rules = Rules.load()
        self.plans = walk(EXAMPLES["triathlon_winter"], self.rules)
        self.plan = self.plans[0]

    def entries(self, sessions, uids) -> list[Entry]:
        return [
            Entry(uid, build_workout(s, Thresholds(), self.rules), NOW) for uid, s in zip(uids, sessions, strict=True)
        ]

    def test_every_line_is_short_and_ends_properly(self) -> None:
        feed = calendar(self.entries(self.plan.sessions, session_uids(self.plan, "p1")))
        self.assertTrue(feed.endswith("END:VCALENDAR\r\n"))
        self.assertNotIn("\n", feed.replace("\r\n", ""))
        self.assertTrue(all(len(line.encode()) <= 75 for line in feed.split("\r\n")))

    def test_one_all_day_entry_per_session(self) -> None:
        lines = unfold(calendar(self.entries(self.plan.sessions, session_uids(self.plan, "p1"))))
        self.assertEqual(lines.count("BEGIN:VEVENT"), len(self.plan.sessions))
        starts = [x.removeprefix("DTSTART;VALUE=DATE:") for x in lines if x.startswith("DTSTART")]
        self.assertEqual(starts, [f"{s.day:%Y%m%d}" for s in self.plan.sessions])
        for prefix in ("UID:", "DTSTAMP:", "DTEND;VALUE=DATE:", "SUMMARY:"):
            self.assertEqual(sum(x.startswith(prefix) for x in lines), len(self.plan.sessions), prefix)

    def test_a_moved_session_keeps_its_entry(self) -> None:
        uids = session_uids(self.plan, "p1")
        first = self.plan.sessions[0]
        moved = (replace(first, day=first.day + timedelta(days=1)), *self.plan.sessions[1:])
        before, after = (unfold(calendar(self.entries(s, uids))) for s in (self.plan.sessions, moved))
        self.assertEqual([x for x in before if x[:4] == "UID:"], [x for x in after if x[:4] == "UID:"])
        self.assertNotEqual(before, after)

    def test_uids_are_unique_over_the_season(self) -> None:
        uids = [uid for plan in self.plans for uid in session_uids(plan, "p1")]
        self.assertEqual(len(uids), len(set(uids)))
        self.assertTrue(all(re.fullmatch(r"[a-z0-9_@-]+", uid) for uid in uids))

    def test_special_characters_are_escaped(self) -> None:
        lines = unfold(calendar([], name="Training; Florian, 2027\\x"))
        self.assertIn("X-WR-CALNAME:Training\\; Florian\\, 2027\\\\x", lines)

    def test_folding_never_cuts_a_character(self) -> None:
        line = "SUMMARY:" + "ä" * 100
        folded = _fold(line)
        self.assertEqual(folded.replace("\r\n ", ""), line)
        self.assertTrue(all(len(part.encode()) <= 75 for part in folded.split("\r\n")))

    def test_errors(self) -> None:
        entry = self.entries(self.plan.sessions[:1], ["a"])[0]
        with self.assertRaises(ValueError):
            calendar([entry, entry])
        with self.assertRaises(ValueError):
            calendar([replace(entry, changed=datetime(2026, 12, 20))])

    def test_last_day_of_the_year(self) -> None:
        session = replace(self.plan.sessions[0], day=date(2026, 12, 31))
        self.assertIn("DTEND;VALUE=DATE:20270101", unfold(calendar(self.entries([session], ["a"]))))


if __name__ == "__main__":
    unittest.main()
