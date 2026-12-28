"""The devices that get notifications, and the times of the day (/v1/push)."""

import json
import unittest
from datetime import datetime, time
from unittest import mock

import httpx
from cryptography.hazmat.primitives.asymmetric import ec

from app.api.routers.push import get_push_sender
from app.main import app
from app.models import DaySettings, PushSubscription, SecurityEvent, User, UserSession
from app.services.webpush.crypto import public_bytes
from app.services.webpush.encoding import b64url_encode
from app.services.webpush.keys import ensure_vapid_keys
from app.services.webpush.sender import PushSender
from app.services.webpush.vapid import Vapid
from tests.support import PASSWORD, UsersSetupMixin, push_subscription
from tests.test_webpush_crypto import decrypt

DEVICES = "/v1/push/subscriptions"


class PushTestCase(UsersSetupMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.requests: list[httpx.Request] = []
        self.status = 201

        def sender():
            with self.env.SessionLocal() as db:
                yield self.sender(db)

        app.dependency_overrides[get_push_sender] = sender

    def sender(self, db) -> PushSender:
        """On a push service that only notes what it gets."""

        def handler(request: httpx.Request) -> httpx.Response:
            self.requests.append(request)
            return httpx.Response(self.status)

        vapid = Vapid(ensure_vapid_keys(db), "https://training.example.org")
        return PushSender(vapid, httpx.Client(transport=httpx.MockTransport(handler)))

    def subscribe(self, name: str = "one", client=None, status: int = 201, **extra) -> dict:
        response = (client or self.alex).post(DEVICES, json=push_subscription(name, **extra))
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def refused(self, response, status: int, code: str) -> None:
        self.assertEqual((response.status_code, response.json()["detail"]["code"]), (status, code), response.text)

    def names(self) -> list[str]:
        with self.env.SessionLocal() as db:
            return [row.endpoint.rsplit("/", 1)[1] for row in db.query(PushSubscription).order_by(PushSubscription.id)]

    def sent_to(self) -> list[str]:
        return [request.url.path.rsplit("/", 1)[1] for request in self.requests]


class ConfigTests(PushTestCase):
    def test_the_public_key_stays_the_same(self):
        first = self.alex.get("/v1/push/config").json()
        self.assertTrue(first["enabled"])
        self.assertEqual(len(first["public_key"]), 87)
        self.assertEqual(self.sam.get("/v1/push/config").json(), first)

    def test_needs_a_login(self):
        for path in ("config", "times", "subscriptions"):
            self.assertEqual(self.env.client(None).get(f"/v1/push/{path}").status_code, 401, path)

    def test_turned_off_on_the_server(self):
        with mock.patch.dict("os.environ", {"PUSH_ENABLED": "false"}):
            self.assertEqual(self.alex.get("/v1/push/config").json(), {"enabled": False, "public_key": None})
            for method, path in (("GET", ""), ("POST", ""), ("DELETE", "/1"), ("POST", "/1/test")):
                body = push_subscription() if (method, path) == ("POST", "") else None
                self.refused(self.alex.request(method, DEVICES + path, json=body), 404, "push_disabled")


class TimesTests(PushTestCase):
    def test_as_it_comes_and_chosen(self):
        self.assertEqual(
            self.alex.get("/v1/push/times").json(), {"morning_latest": "09:00:00", "evening_at": "20:30:00"}
        )
        chosen = {"morning_latest": "07:15:00", "evening_at": "21:45:00"}
        response = self.alex.put("/v1/push/times", json={"morning_latest": "07:15", "evening_at": "21:45"})
        self.assertEqual((response.status_code, response.json()), (200, chosen), response.text)
        self.assertEqual(self.alex.get("/v1/push/times").json(), chosen)
        # Nobody else's day changes with it
        self.assertEqual(self.sam.get("/v1/push/times").json()["evening_at"], "20:30:00")

    def test_the_challenges_keep_their_settings(self):
        """Both stand in the same row."""
        self.assertEqual(self.alex.put("/v1/challenges/ready/steps", json={"on": False}).status_code, 200)
        self.alex.put("/v1/push/times", json={"morning_latest": "07:15", "evening_at": "21:45"})
        ready = {row["key"]: row["on"] for row in self.alex.get("/v1/challenges").json()["ready"]}
        self.assertFalse(ready["steps"])
        self.alex.put("/v1/challenges/ready/steps", json={"on": True})
        self.assertEqual(self.alex.get("/v1/push/times").json()["morning_latest"], "07:15:00")

    def test_only_a_morning_and_an_evening(self):
        for change in (
            {"morning_latest": "05:29"},
            {"morning_latest": "12:01"},
            {"evening_at": "17:59"},
            {"evening_at": "23:31"},
            {"evening_at": "20:30:10"},
            {"evening_at": "20:30+01:00"},
            {"evening_at": "soon"},
        ):
            body = {"morning_latest": "09:00", "evening_at": "20:30", **change}
            self.assertEqual(self.alex.put("/v1/push/times", json=body).status_code, 422, change)
        with self.env.SessionLocal() as db:
            self.assertEqual(db.query(DaySettings).count(), 0)


class DeviceTests(PushTestCase):
    def test_subscribe_list_refresh_remove(self):
        self.alex.headers["User-Agent"] = "Mozilla/5.0 (iPhone)"
        device = self.subscribe()
        self.assertEqual((device["current"], device["device"]), (True, "iPhone · Safari"))
        self.assertEqual((device["morning"], device["evening"]), (True, True))
        # The profile sends the same subscription again whenever it is opened: no second device
        self.assertEqual(self.subscribe(status=200)["id"], device["id"])
        listed = self.alex.get(DEVICES).json()
        self.assertEqual([row["id"] for row in listed], [device["id"]])
        self.assertNotIn("endpoint", listed[0])
        self.assertFalse(self.env.client("alex").get(DEVICES).json()[0]["current"])
        self.assertEqual(self.alex.delete(f"{DEVICES}/{device['id']}").status_code, 204)
        self.assertEqual(self.names(), [])
        with self.env.SessionLocal() as db:
            events = [row.event for row in db.query(SecurityEvent).order_by(SecurityEvent.id)]
        self.assertEqual(
            [event for event in events if event.startswith("push.")], ["push.device_added", "push.device_removed"]
        )

    def test_morning_and_evening_on_their_own(self):
        device = self.subscribe(morning=False, evening=True)
        self.assertEqual((device["morning"], device["evening"]), (False, True))
        # Sent again without saying which: it stays
        again = self.subscribe(status=200)
        self.assertEqual((again["morning"], again["evening"]), (False, True))
        changed = self.subscribe(status=200, morning=True, evening=False)
        self.assertEqual((changed["id"], changed["morning"], changed["evening"]), (device["id"], True, False))
        self.refused(self.sam.delete(f"{DEVICES}/{device['id']}"), 404, "push_not_found")

    def test_a_new_address_of_the_same_device(self):
        """The browser may replace a subscription at any time (pushsubscriptionchange)."""
        self.subscribe("old", morning=False, evening=True)
        old = "https://fcm.googleapis.com/fcm/send/old"
        device = self.subscribe("new", old_endpoint=old)
        self.assertEqual(self.names(), ["new"])
        self.assertEqual((device["morning"], device["evening"]), (False, True))
        # Nobody takes away the device of someone else
        self.subscribe("sams", client=self.sam, old_endpoint="https://fcm.googleapis.com/fcm/send/new")
        self.assertEqual(self.names(), ["new", "sams"])

    def test_a_renewal_adds_nobody(self):
        # What a browser sends on its own: it must not turn on what was ended from elsewhere
        self.subscribe("one", status=404, refresh=True)
        self.subscribe("one", evening=False)
        self.assertFalse(self.subscribe("one", status=200, refresh=True)["evening"])
        old = push_subscription("one")["endpoint"]
        self.assertFalse(self.subscribe("two", refresh=True, old_endpoint=old)["evening"])
        self.assertEqual(self.names(), ["two"])
        # Another person at the same browser: theirs stays off, and the first one's stays as it is
        self.subscribe("two", client=self.sam, status=404, refresh=True)
        self.assertEqual(self.names(), ["two"])

    def test_moves_to_whoever_is_logged_in(self):
        self.subscribe("shared", evening=False)
        moved = self.subscribe("shared", client=self.sam)
        self.assertEqual((moved["morning"], moved["evening"]), (True, True))
        self.assertEqual(self.alex.get(DEVICES).json(), [])
        self.assertEqual(len(self.sam.get(DEVICES).json()), 1)

    def test_only_known_push_services(self):
        for endpoint in (
            "https://evil.example/x",
            "http://fcm.googleapis.com/fcm/send/x",
            "https://127.0.0.1/x",
            "https://fcm.googleapis.com.evil.example/x",
        ):
            response = self.alex.post(DEVICES, json={**push_subscription(), "endpoint": endpoint})
            self.refused(response, 422, "push_endpoint_not_allowed")
        response = self.alex.post(DEVICES, json={**push_subscription(), "keys": {"p256dh": "AAAA", "auth": "AAAA"}})
        self.refused(response, 422, "push_invalid_keys")
        self.assertEqual(self.names(), [])
        with mock.patch.dict("os.environ", {"PUSH_ALLOWED_HOSTS": "push.example.org"}):
            body = {**push_subscription(), "endpoint": "https://push.example.org/x"}
            self.assertEqual(self.alex.post(DEVICES, json=body).status_code, 201)

    def test_at_most_twenty(self):
        for number in range(20):
            self.subscribe(str(number))
        self.refused(self.alex.post(DEVICES, json=push_subscription("21")), 422, "push_too_many_devices")
        self.subscribe("3", status=200)
        self.subscribe("21", old_endpoint="https://fcm.googleapis.com/fcm/send/3")

    def test_a_key_for_another_app_does_not_get_there(self):
        token = self.alex.post("/v1/account/tokens", json={"label": "vorzimma", "scopes": ["read"]}).json()["token"]
        response = self.env.client(None).get(DEVICES, headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(response.status_code, 403, response.text)


class LogoutTests(PushTestCase):
    def test_logging_out_ends_them_on_this_device_only(self):
        self.subscribe("this")
        self.subscribe("other", client=self.env.client("alex"))
        self.assertEqual(self.alex.post("/v1/auth/logout").status_code, 204)
        self.assertEqual(self.names(), ["other"])

    def test_ending_other_sessions_ends_theirs(self):
        for name in ("two", "three"):
            self.subscribe(name, client=self.env.client("alex"))
        self.subscribe("one")
        sessions = self.alex.get("/v1/account/sessions").json()
        self.alex.delete(f"/v1/account/sessions/{next(s['id'] for s in sessions if not s['current'])}")
        self.assertEqual(len(self.names()), 2)
        self.alex.post("/v1/account/sessions/revoke-others")
        self.assertEqual(self.names(), ["one"])

    def test_a_new_password_ends_all_others(self):
        self.subscribe("other", client=self.env.client("alex"))
        self.subscribe("one")
        body = {"current_password": PASSWORD, "new_password": "ein-anderes-passwort-9"}
        self.assertEqual(self.alex.post("/v1/account/password", json=body).status_code, 204)
        self.assertEqual(self.names(), ["one"])

    def test_a_session_that_ran_out_keeps_its_device(self):
        """Nobody logged out there: the balance keeps coming, and a tap leads to the login."""
        self.subscribe()
        with self.env.SessionLocal() as db:
            db.query(UserSession).filter_by(user_id=self.alex_id).update({"expires_at": datetime(2026, 1, 1)})
            db.commit()
        self.assertEqual(self.alex.get(DEVICES).status_code, 401)
        self.assertEqual(self.names(), ["one"])
        with self.env.SessionLocal() as db:
            self.assertIsNone(db.query(PushSubscription).one().session_id)

    def test_export_and_deletion(self):
        self.subscribe()
        self.alex.put("/v1/push/times", json={"morning_latest": "07:15", "evening_at": "21:45"})
        with self.env.SessionLocal() as db:
            db.query(DaySettings).one().morning_sent_on = self.env.today
            db.commit()
        text = self.alex.get("/v1/account/export.json").text
        body = json.loads(text)
        self.assertEqual([row["morning"] for row in body["notifications"]], [True])
        self.assertNotIn("fcm.googleapis.com", text)
        settings = body["challenges"]["settings"][0]
        self.assertEqual((settings["morning_latest"], settings["evening_at"]), ("07:15:00", "21:45:00"))
        self.assertNotIn("morning_sent_on", settings)
        self.env.create_user("robin", role="admin")
        response = self.alex.request("DELETE", "/v1/account", json={"password": PASSWORD})
        self.assertEqual(response.status_code, 204, response.text)
        with self.env.SessionLocal() as db:
            self.assertEqual((db.query(PushSubscription).count(), db.query(DaySettings).count()), (0, 0))


class TryTests(PushTestCase):
    def test_says_that_it_arrives(self):
        receiver = ec.generate_private_key(ec.SECP256R1())
        keys = {"p256dh": b64url_encode(public_bytes(receiver)), "auth": b64url_encode(b"0123456789abcdef")}
        self.alex.headers["Accept-Language"] = "de-AT,de;q=0.9"
        device = self.subscribe(keys=keys)
        self.assertEqual(self.alex.post(f"{DEVICES}/{device['id']}/test").status_code, 204)
        self.assertEqual(self.sent_to(), ["one"])
        payload = json.loads(decrypt(self.requests[0].content, receiver, b"0123456789abcdef"))
        self.assertEqual(payload["body"], "Mitteilungen von rennma kommen auf diesem Gerät an.")
        self.assertIsNotNone(self.alex.get(DEVICES).json()[0]["last_success_at"])
        # The language chosen in the app comes before the one of the browser
        with self.env.SessionLocal() as db:
            db.get(User, self.alex_id).locale = "en"
            db.commit()
        self.alex.post(f"{DEVICES}/{device['id']}/test")
        payload = json.loads(decrypt(self.requests[1].content, receiver, b"0123456789abcdef"))
        self.assertEqual(payload["body"], "Notifications from rennma reach this device.")

    def test_a_device_that_is_gone_is_removed(self):
        device = self.subscribe()
        self.status = 410
        self.refused(self.alex.post(f"{DEVICES}/{device['id']}/test"), 410, "push_gone")
        self.assertEqual(self.names(), [])

    def test_a_failure_is_said_and_kept(self):
        device = self.subscribe()
        self.status = 400
        with self.assertLogs("app.services.webpush.sender", "WARNING"):
            self.refused(self.alex.post(f"{DEVICES}/{device['id']}/test"), 502, "push_send_failed")
        self.assertEqual(self.alex.get(DEVICES).json()[0]["last_error"], "HTTP 400")

    def test_not_more_than_five(self):
        device = self.subscribe()
        for _ in range(5):
            self.assertEqual(self.alex.post(f"{DEVICES}/{device['id']}/test").status_code, 204)
        self.assertEqual(self.alex.post(f"{DEVICES}/{device['id']}/test").status_code, 429)
        self.assertEqual(len(self.requests), 5)
        self.refused(self.sam.post(f"{DEVICES}/{device['id']}/test"), 404, "push_not_found")


class StoredTimesTests(PushTestCase):
    def test_a_time_is_stored_as_a_time(self):
        self.alex.put("/v1/push/times", json={"morning_latest": "07:15", "evening_at": "21:45"})
        with self.env.SessionLocal() as db:
            self.assertEqual(db.query(DaySettings).one().evening_at, time(21, 45))


if __name__ == "__main__":
    unittest.main()
