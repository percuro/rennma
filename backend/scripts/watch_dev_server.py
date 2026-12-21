#!/usr/bin/env python3
"""Stand in for rennma while there is no API yet: serves an example week to the Connect IQ simulator.

    python3 scripts/watch_dev_server.py                 http://127.0.0.1:8765, key "test"
    python3 scripts/watch_dev_server.py gran_fondo 8765

Only on this computer (127.0.0.1) and only with made-up data. The simulator needs "Use Device HTTPS
Requirements" switched off; the real watch needs rennma's HTTPS address.
"""

from __future__ import annotations

import hmac
import json
import sys
from datetime import UTC, date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.planning import Kind, Rules, Threshold, Thresholds, build_workout, export_workout  # noqa: E402
from app.services.planning.watch import watch_feed  # noqa: E402
from tests.planning_examples import EXAMPLES, walk  # noqa: E402

KEY = "test"
FIT_TYPE = "application/fit"
MADE_UP = Thresholds(heart_rate=Threshold(165), run_speed=Threshold(3.4), power=Threshold(230))


class Example:
    """One example season, seen from a given day."""

    def __init__(self, name: str, today: date) -> None:
        self.rules, self.goal, self.today = Rules.load(), EXAMPLES[name].goal, today
        plans = walk(EXAMPLES[name], self.rules)
        self.week = next((p for p in reversed(plans) if p.frame.start <= today), plans[0])
        self.workouts = {
            f"{s.day:%Y%m%d}-{n}": build_workout(s, MADE_UP, self.rules)
            for p in plans
            for n, s in enumerate(p.sessions)
        }

    def feed(self) -> dict:
        planned = sum(s.minutes for s in self.week.sessions if s.kind is not Kind.STRENGTH)
        # As if every session before today had been done
        gone = {w.session.day for w in self.workouts.values() if w.session.day < self.today}
        return watch_feed(list(self.workouts.items()), self.today, self.goal, planned, planned // 3, gone)

    def answer(self, path: str, authorization: str | None) -> tuple[int, str, bytes]:
        if not hmac.compare_digest(authorization or "", f"Bearer {KEY}"):
            return 401, "application/json", b'{"detail":"key"}'
        if path == "/api/watch/feed":
            return 200, "application/json", json.dumps(self.feed(), ensure_ascii=False).encode()
        uid = path.removeprefix("/api/watch/workout/").removesuffix(".fit")
        workout = self.workouts.get(uid)
        if workout is None or not workout.blocks:
            return 404, "application/json", b'{"detail":"unknown"}'
        return 200, FIT_TYPE, export_workout(workout, "garmin", datetime.now(UTC), self.rules).data


def handler(example: Example) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            status, kind, body = example.answer(self.path.split("?")[0], self.headers.get("Authorization"))
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return Handler


def main() -> None:
    name = sys.argv[1] if len(sys.argv) > 1 else "triathlon_winter"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8765
    server = ThreadingHTTPServer(("127.0.0.1", port), handler(Example(name, date.today())))
    print(f"http://127.0.0.1:{port}/api/watch/feed   key: {KEY}   (Strg+C beendet)")
    server.serve_forever()


if __name__ == "__main__":
    main()
