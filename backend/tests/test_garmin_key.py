"""The Garmin key: checked at Garmin, stored encrypted, never given out, warned about in time."""

import json
import unittest
from unittest import mock

import httpx

from app.models.garmin import GarminLink
from app.services import secret_box
from tests.garmin_fake import KEY
from tests.support import UsersSetupMixin


def code(response, status_code: int) -> str:
    assert response.status_code == status_code, f"{response.status_code} != {status_code}: {response.text}"
    return response.json()["detail"]["code"]


class GarminKeyTests(UsersSetupMixin, unittest.TestCase):
    def connect(self, client=None, key: str | None = KEY, expires_on: str = "2027-02-24"):
        return (client or self.alex).put("/v1/garmin/key", json={"key": key, "expires_on": expires_on})

    def test_nothing_is_connected_at_first(self):
        state = self.alex.get("/v1/garmin").json()
        self.assertEqual((state["state"], state["busy"], state["activities"]), ("none", False, 0))
        self.assertEqual(code(self.alex.post("/v1/garmin/sync"), 409), "garmin_not_connected")

    def test_a_key_is_stored_encrypted_and_only_its_end_is_shown(self):
        response = self.connect()
        self.assertEqual(response.status_code, 200, response.text)
        state = response.json()
        self.assertEqual((state["state"], state["hint"], state["days_left"]), ("ok", "1234", 92))
        # The import has not started yet, but it will
        self.assertEqual((state["busy"], state["importing"], state["expires_soon"]), (True, True, False))
        self.assertNotIn(KEY, response.text + self.alex.get("/v1/garmin").text)
        connection = self.env.engine.raw_connection()
        try:
            dump = "\n".join(connection.driver_connection.iterdump())
        finally:
            connection.close()
        self.assertNotIn(KEY, dump)
        for token in self.env.garmin.tokens:
            self.assertNotIn(token, dump)
        with self.env.SessionLocal() as db:
            self.assertEqual(secret_box.unseal(db.query(GarminLink).one().secret), KEY)

    def test_a_key_garmin_refuses_is_not_stored(self):
        self.assertEqual(code(self.connect(key="not-the-right-key"), 422), "garmin_key_refused")
        self.assertEqual(self.alex.get("/v1/garmin").json()["state"], "none")

    def test_wrong_keys_do_not_flood_garmin(self):
        for _ in range(5):
            self.connect(key="not-the-right-key")
        self.assertEqual(code(self.connect(key="not-the-right-key"), 429), "too_many_attempts")

    def test_garmin_not_answering_is_no_wrong_key(self):
        def down(request):
            raise httpx.ConnectError("no route")

        self.env.garmin.transport = httpx.MockTransport(down)
        self.assertEqual(code(self.connect(), 502), "garmin_unavailable")

    def test_the_date_must_be_possible(self):
        for day in ("2026-11-23", "2028-01-01"):
            self.assertEqual(code(self.connect(expires_on=day), 422), "garmin_expiry_out_of_range")
        self.assertEqual(self.connect(expires_on="2026-11-24").status_code, 200)

    def test_a_key_with_a_line_break_is_refused_before_it_is_sent(self):
        self.assertEqual(self.connect(key="made-up\r\nX-Other: header").status_code, 422)
        self.assertEqual(self.env.garmin.tokens_given, 0)

    def test_the_date_can_be_corrected_without_the_key(self):
        self.assertEqual(code(self.connect(key=None), 409), "garmin_not_connected")
        self.connect(expires_on="2026-11-25")
        state = self.connect(key=None, expires_on="2027-05-01").json()
        self.assertEqual((state["expires_on"], state["hint"]), ("2027-05-01", "1234"))
        self.assertEqual(self.env.garmin.tokens_given, 1)

    def test_warns_two_weeks_before_the_end(self):
        self.assertFalse(self.connect(expires_on="2026-12-09").json()["expires_soon"])
        self.assertTrue(self.connect(expires_on="2026-12-08").json()["expires_soon"])

    def test_a_key_past_its_date_asks_for_a_new_one(self):
        self.connect(expires_on="2026-11-24")
        with self.env.SessionLocal() as db:
            db.query(GarminLink).one().expires_on = self.env.today.replace(day=23)
            db.commit()
        state = self.alex.get("/v1/garmin").json()
        self.assertEqual((state["state"], state["busy"], state["expires_soon"]), ("expired", False, False))
        self.assertEqual(code(self.alex.post("/v1/garmin/sync"), 409), "garmin_key_refused")

    def test_everyone_has_their_own(self):
        self.connect()
        self.assertEqual(self.sam.get("/v1/garmin").json()["state"], "none")
        self.assertEqual(self.sam.delete("/v1/garmin/key").status_code, 204)
        self.assertEqual(self.alex.get("/v1/garmin").json()["state"], "ok")
        self.assertEqual(self.env.client(None).get("/v1/garmin").status_code, 401)

    def test_remove(self):
        self.connect()
        self.assertEqual(self.alex.delete("/v1/garmin/key").status_code, 204)
        self.assertEqual(self.alex.get("/v1/garmin").json()["state"], "none")
        events = [event["event"] for event in self.alex.get("/v1/account/security-log").json()["events"]]
        self.assertEqual(events[:2], ["account.garmin_key_removed", "account.garmin_key_set"])

    def test_the_export_names_the_key_only_by_its_end(self):
        self.connect()
        export = self.alex.get("/v1/account/export.json")
        self.assertNotIn(KEY, export.text)
        self.assertEqual(json.loads(export.text)["garmin"]["key_hint"], "1234")

    def test_garmin_url_is_only_for_tests(self):
        from app.config import get_garmin_url

        self.assertEqual(get_garmin_url(), "https://personal.connectapi.garmin.com")
        with mock.patch.dict("os.environ", {"GARMIN_URL": "http://localhost:5601/"}):
            self.assertEqual(get_garmin_url(), "http://localhost:5601")


if __name__ == "__main__":
    unittest.main()
