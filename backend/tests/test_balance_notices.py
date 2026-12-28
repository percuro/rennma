"""The job that says in the morning and in the evening that the balance is there."""

import json
import unittest
from datetime import date, time, timedelta
from unittest import mock

from cryptography.hazmat.primitives.asymmetric import ec

from app.api.dependencies.clock import FixedClock
from app.models import DailyValues, PushSubscription, User
from app.services.balance_notices import BalanceNotices, evening_is_due, morning_is_due
from app.services.webpush.crypto import public_bytes
from app.services.webpush.encoding import b64url_encode
from tests.test_push import DEVICES, PushTestCase
from tests.test_webpush_crypto import decrypt


class DueTests(unittest.TestCase):
    def test_the_morning_comes_with_the_night(self):
        latest = time(9)
        for at, there, due in (
            (time(4, 59), True, False),
            (time(5), True, True),
            (time(5), False, False),
            (time(8, 59, 59), False, False),
            (time(9), False, True),
            (time(9, 14), False, True),
            (time(9, 15), False, False),
            (time(9, 15), True, False),
        ):
            self.assertIs(morning_is_due(at, latest, there), due, (at, there))

    def test_the_evening_at_its_time(self):
        for at, due in ((time(20, 29), False), (time(20, 30), True), (time(20, 44), True), (time(20, 45), False)):
            self.assertIs(evening_is_due(at, time(20, 30)), due, at)
        # The latest one that can be chosen stays on its day
        self.assertTrue(evening_is_due(time(23, 44), time(23, 30)))


class NoticesTestCase(PushTestCase):
    def setUp(self):
        super().setUp()
        self.seconds = 0.0
        self.clock = FixedClock(self.env.today, 4)
        self.job = BalanceNotices(self.env.SessionLocal, self.clock, lambda: self.seconds, self.sender)

    def at(self, hour: int, minute: int = 0, day: date | None = None) -> int:
        """How many notifications go out at that time."""
        self.clock.at, self.clock.day = time(hour, minute), day or self.clock.day
        self.seconds += 60
        return self.job.run_due()

    def night(self, user_id: int | None = None, **values) -> None:
        with self.env.SessionLocal() as db:
            values = {"sleep_seconds": 27000, **values}
            db.add(DailyValues(user_id=user_id or self.alex_id, day=self.clock.day, **values))
            db.commit()


class MorningTests(NoticesTestCase):
    def test_as_soon_as_the_night_is_there_and_only_once(self):
        self.subscribe()
        self.assertEqual([self.at(5), self.at(6, 30)], [0, 0])
        self.night()
        self.assertEqual([self.at(6, 31), self.at(6, 32), self.at(9)], [1, 0, 0])
        self.assertEqual(self.requests[0].headers["Topic"], "balance")
        # The next day again
        tomorrow = self.clock.day + timedelta(days=1)
        self.assertEqual([self.at(6, day=tomorrow), self.at(9, day=tomorrow)], [0, 1])

    def test_without_a_night_at_the_latest_time(self):
        self.subscribe()
        self.alex.put("/v1/push/times", json={"morning_latest": "07:30", "evening_at": "20:30"})
        self.assertEqual([self.at(7, 29), self.at(7, 30), self.at(7, 31)], [0, 1, 0])

    def test_not_for_who_was_there_already(self):
        self.subscribe()
        self.night(feeling=4)
        self.subscribe("sams", client=self.sam)
        self.night(self.sam_id, feeling_skipped=True)
        self.assertEqual([self.at(6), self.at(9)], [0, 0])

    def test_dropped_after_a_long_interruption(self):
        self.subscribe()
        self.night()
        self.assertEqual([self.at(9, 20), self.at(11)], [0, 0])

    def test_once_a_minute(self):
        self.subscribe()
        self.at(5)
        self.night()
        self.clock.at = time(6)
        self.seconds += 59
        self.assertEqual(self.job.run_due(), 0)
        self.seconds += 1
        self.assertEqual(self.job.run_due(), 1)


class EveningTests(NoticesTestCase):
    def test_at_its_time_and_only_once(self):
        self.subscribe()
        self.assertEqual([self.at(20, 29), self.at(20, 31), self.at(20, 32)], [0, 1, 0])

    def test_each_device_what_it_wants(self):
        self.subscribe("morning", evening=False)
        self.subscribe("evening", client=self.env.client("alex"), morning=False)
        self.subscribe("none", client=self.env.client("alex"), morning=False, evening=False)
        self.subscribe("sams", client=self.sam)
        self.night()
        self.assertEqual(self.at(6), 1)
        self.assertEqual(self.sent_to(), ["morning"])
        self.assertEqual(self.at(20, 30), 2)
        self.assertEqual(self.sent_to()[1:], ["evening", "sams"])


class TroubleTests(NoticesTestCase):
    def test_a_device_that_is_gone_is_removed(self):
        self.subscribe()
        self.status = 410
        self.assertEqual(self.at(20, 30), 0)
        self.assertEqual(self.names(), [])

    def test_a_failure_is_not_repeated(self):
        """Better none than two; the profile says that the last one did not arrive."""
        self.subscribe()
        self.status = 500
        with self.assertLogs("app.services.webpush.sender", "WARNING"):
            self.assertEqual(self.at(20, 30), 0)
        self.status = 201
        self.assertEqual(self.at(20, 31), 0)
        self.assertEqual(self.alex.get(DEVICES).json()[0]["last_error"], "HTTP 500")

    def test_nobody_who_cannot_log_in(self):
        self.subscribe()
        with self.env.SessionLocal() as db:
            db.get(User, self.alex_id).is_active = False
            db.commit()
        self.assertEqual(self.at(20, 30), 0)

    def test_turned_off_on_the_server(self):
        self.subscribe()
        with mock.patch.dict("os.environ", {"PUSH_ENABLED": "false"}):
            self.assertEqual(self.at(20, 30), 0)
        self.assertEqual(self.requests, [])


class WordsTests(NoticesTestCase):
    def words(self, receiver: ec.EllipticCurvePrivateKey) -> dict:
        return json.loads(decrypt(self.requests.pop().content, receiver, b"0123456789abcdef"))

    def test_the_same_for_everybody(self):
        """A lock screen is read by others: whether somebody is ill or slept badly does not show."""
        receiver = ec.generate_private_key(ec.SECP256R1())
        keys = {"p256dh": b64url_encode(public_bytes(receiver)), "auth": b64url_encode(b"0123456789abcdef")}
        self.alex.headers["Accept-Language"] = "de"
        self.subscribe(keys=keys)
        said = []
        for offset, entry in enumerate((None, {"kind": "illness", "severity": "severe"})):
            day = self.clock.day + timedelta(days=offset)
            self.env.today = day
            if entry is not None:
                response = self.alex.post("/v1/health-entries", json={**entry, "start": day.isoformat()})
                self.assertEqual(response.status_code, 201, response.text)
            self.clock.day = day
            self.night(sleep_seconds=30000 - offset * 15000)
            self.assertEqual(self.at(6), 1)
            morning = self.words(receiver)
            self.assertEqual(self.at(20, 30), 1)
            said.append((morning, self.words(receiver)))
        self.assertEqual(said[0], said[1])
        morning, evening = said[0]
        self.assertEqual(
            morning, {"title": "Morgenbilanz", "body": "Sieh nach, was heute passt.", "tag": "balance", "url": "/"}
        )
        self.assertEqual(evening["title"], "Abendbilanz")

    def test_the_language_of_the_browser_without_a_chosen_one(self):
        self.alex.headers["Accept-Language"] = "fr"
        self.subscribe()
        with self.env.SessionLocal() as db:
            self.assertEqual(db.query(PushSubscription).one().locale, "en")


if __name__ == "__main__":
    unittest.main()
