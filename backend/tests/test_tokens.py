"""Keys for other apps: read the owner's training days, and nothing else."""

import re
import unittest
from datetime import timedelta

from fastapi.testclient import TestClient

from app.main import app
from app.models.api_token import ApiToken
from app.services.auth_service import utcnow
from app.services.token_service import TOKEN_ROUTES, TOKENS_PER_ACCOUNT, token_rate_limiter
from tests.support import PASSWORD, UsersSetupMixin

TODAY = "/v1/overview/today"


def code(response) -> str:
    return response.json()["detail"]["code"]


# No change is reachable with a key, so the CSRF check keeps refusing changes without a browser
# first; reading routes refuse a key themselves
REFUSED = ("token_not_allowed", "csrf_rejected")


def all_routes() -> set[tuple[str, str]]:
    paths = app.openapi()["paths"]
    return {(method.upper(), path) for path, operations in paths.items() for method in operations}


class TokenTest(UsersSetupMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        # Another app: no cookies, no CSRF header, no Origin
        self.other_app = TestClient(app)

    def make(self, client=None, **fields) -> dict:
        response = (client or self.alex).post(
            "/v1/account/tokens", json={"label": "Start page", "scopes": ["read"], **fields}
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def call(self, token: dict | str, method: str, path: str, **kwargs):
        raw = token if isinstance(token, str) else token["token"]
        return self.other_app.request(method, path, headers={"Authorization": f"Bearer {raw}"}, **kwargs)

    def test_the_key_is_shown_once_and_only_its_hash_is_kept(self):
        token = self.make()
        self.assertTrue(token["token"].startswith("ak_"))
        self.assertEqual(token["scopes"], ["read"])
        listed = self.alex.get("/v1/account/tokens").json()
        self.assertEqual([item["id"] for item in listed], [token["id"]])
        self.assertNotIn("token", listed[0])
        self.assertNotIn(token["token"], self.alex.get("/v1/account/export.json").text)
        with self.env.SessionLocal() as db:
            stored = db.get(ApiToken, token["id"])
            self.assertNotIn(token["token"], (stored.token_hash, stored.label, stored.scopes))

    def test_read_the_day_without_cookie_or_csrf(self):
        token = self.make()
        response = self.call(token, "GET", TODAY)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["date"], "2026-11-24")
        self.assertIsNotNone(self.alex.get("/v1/account/tokens").json()[0]["last_used_at"])

    def test_the_paths_are_the_same_below_the_mount(self):
        from app.web import create_application

        token = self.make()
        mounted = TestClient(create_application())
        headers = {"Authorization": f"Bearer {token['token']}"}
        self.assertEqual(mounted.get(f"/api{TODAY}", headers=headers).status_code, 200)
        self.assertEqual(code(mounted.get("/api/v1/today", headers=headers)), "token_not_allowed")

    def test_only_listed_routes_are_reachable_with_a_key(self):
        token = self.make()
        anonymous = self.env.client(None)
        for method, template in sorted(all_routes()):
            path = re.sub(r"\{(\w+)\}", "1", template)
            body = {} if method in ("POST", "PUT", "PATCH") else None
            response = self.call(token, method, path, json=body)
            if TOKEN_ROUTES.get((method, template)) == "read":
                self.assertNotIn(response.status_code, (401, 403), (method, template, response.text))
            elif (method, template) in TOKEN_ROUTES:
                # Listed for a key of another kind
                self.assertEqual(code(response), "token_missing_scope", (method, template))
            elif anonymous.request(method, path, json=body).status_code == 401:
                # Everything else that needs an account stays closed, whatever it is
                self.assertEqual(response.status_code, 403, (method, template, response.text))
                self.assertIn(code(response), REFUSED, (method, template))

    def test_never_the_account_the_garmin_key_or_the_keys(self):
        token = self.make()
        for method, path in (
            ("GET", "/v1/auth/me"),
            ("DELETE", "/v1/account"),
            ("GET", "/v1/account/tokens"),
            ("POST", "/v1/account/tokens"),
            ("GET", "/v1/account/export.json"),
            ("GET", "/v1/garmin"),
            ("PUT", "/v1/garmin/key"),
            ("GET", "/v1/activities"),
            ("GET", "/v1/admin/users"),
        ):
            response = self.call(token, method, path, json={})
            self.assertEqual(response.status_code, 403, path)
            self.assertEqual(code(response), "token_not_allowed" if method == "GET" else "csrf_rejected", path)

    def test_revoked_expired_unknown_and_deleted_keys_are_refused(self):
        revoked = self.make()
        self.assertEqual(self.alex.delete(f"/v1/account/tokens/{revoked['id']}").status_code, 204)
        self.assertEqual(self.alex.delete(f"/v1/account/tokens/{revoked['id']}").status_code, 204)
        expired = self.make(expires_in_days=30)
        with self.env.SessionLocal() as db:
            db.get(ApiToken, expired["id"]).expires_at = utcnow() - timedelta(seconds=1)
            db.commit()
        for token in (revoked, expired, "ak_not-a-key"):
            response = self.call(token, "GET", TODAY)
            self.assertEqual((response.status_code, code(response)), (401, "token_invalid"))
            self.assertEqual(response.headers["WWW-Authenticate"], "Bearer")
        sams = self.make(client=self.sam)
        self.sam.request("DELETE", "/v1/account", json={"password": PASSWORD})
        self.assertEqual(self.call(sams, "GET", TODAY).status_code, 401)
        failed = [e["event"] for e in self.alex.get("/v1/admin/security-log?failures=true").json()["events"]]
        self.assertIn("auth.token_failed", failed)
        own = [e["event"] for e in self.alex.get("/v1/account/security-log").json()["events"]]
        self.assertIn("token.created", own)
        self.assertIn("token.revoked", own)

    def test_a_deactivated_account_ends_its_keys(self):
        sams = self.make(client=self.sam)
        self.assertEqual(self.call(sams, "GET", TODAY).status_code, 200)
        self.alex.patch(f"/v1/admin/users/{self.sam_id}", json={"is_active": False})
        self.assertEqual(self.call(sams, "GET", TODAY).status_code, 401)

    def test_the_session_wins_over_a_key_in_the_browser(self):
        token = self.make()
        # Sam is logged in; a key sent along does not turn Sam's browser into Alex's key
        response = self.sam.get("/v1/auth/me", headers={"Authorization": f"Bearer {token['token']}"})
        self.assertEqual(response.json()["username"], "sam")
        # And the browser rules for changes stay: without the CSRF header, a cookie request is refused
        browser = TestClient(app, cookies=self.sam.cookies)
        refused = browser.post("/v1/garmin/sync", headers={"Authorization": f"Bearer {token['token']}"})
        self.assertEqual(refused.status_code, 403)

    def test_a_key_in_the_address_is_not_read_here(self):
        token = self.make()
        self.assertEqual(self.other_app.get(f"{TODAY}?key={token['token']}").status_code, 401)

    def test_too_many_wrong_keys_from_one_address(self):
        for _ in range(token_rate_limiter.ip_limit):
            self.call("ak_wrong", "GET", TODAY)
        self.assertEqual(self.call("ak_wrong", "GET", TODAY).status_code, 429)

    def test_limits_of_creating(self):
        for fields in ({"scopes": []}, {"scopes": ["admin"]}, {"expires_in_days": 7}, {"label": ""}):
            with self.subTest(fields=fields):
                body = {"label": "x", "scopes": ["read"], **fields}
                self.assertEqual(self.alex.post("/v1/account/tokens", json=body).status_code, 422)
        self.assertEqual(self.alex.delete("/v1/account/tokens/9999").status_code, 404)
        # Someone else's key cannot be revoked
        sams = self.make(client=self.sam)
        self.assertEqual(self.alex.delete(f"/v1/account/tokens/{sams['id']}").status_code, 404)
        for _ in range(TOKENS_PER_ACCOUNT):
            self.make()
        response = self.alex.post("/v1/account/tokens", json={"label": "x", "scopes": ["read"]})
        self.assertEqual((response.status_code, code(response)), (409, "token_limit_reached"))


if __name__ == "__main__":
    unittest.main()
