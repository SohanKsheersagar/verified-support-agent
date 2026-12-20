"""Verify bearer-mode HTTP boundaries with ephemeral signing keys and local JWKS."""

import hashlib
import os
import tempfile
import time
import unittest
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app.api import identity
from app.main import app
from app.storage.accounts import provision, seed
from app.storage.db import transaction

ISSUER = "https://accounts.example.invalid/"
AUDIENCE = "support-api"


class IdentityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        public_key = jwt.algorithms.RSAAlgorithm.to_jwk(cls.key.public_key(), as_dict=True)
        cls.keys = {"keys": [dict(public_key, kid="demo", use="sig", alg="RS256")]}

    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(
            patch.dict(
                os.environ,
                DATABASE_URL="",
                SUPPORT_DB=folder + "/identity.db",
                AUTH_MODE="bearer",
                AUTH_JWKS_URL=ISSUER + "keys",
                AUTH_ISSUER=ISSUER,
                AUTH_AUDIENCE=AUDIENCE,
                SUPPORT_SHOWCASE="true",
            )
        )
        identity.issuer.cache_clear()
        self.addCleanup(identity.issuer.cache_clear)
        self.enterContext(patch.object(jwt.PyJWKClient, "fetch_data", return_value=self.keys))
        self.client = self.enterContext(
            TestClient(app, base_url="https://testserver", headers={"X-Support": "1"})
        )
        with transaction(True) as db:
            for account, role in (("C01", "customer"), ("admin", "staff")):
                provision(db, account, account, "standard", role, "local-password")
                db.execute(
                    "INSERT INTO identities VALUES (?,?,?)", (ISSUER, "subject-" + account, account)
                )

    def auth(self, key=None, typ="at+jwt", kid="demo", **updates):
        now = int(time.time())
        claims = dict(iss=ISSUER, aud=AUDIENCE, sub="subject-C01", iat=now - 60, exp=now + 300)
        token = jwt.encode(
            claims | updates, key or self.key, algorithm="RS256", headers={"typ": typ, "kid": kid}
        )
        return {"Authorization": "Bearer " + token}

    def test_local_role_controls_access(self):
        override = self.auth(role="staff", account_id="admin", scope="admin")
        self.assertEqual(self.client.get("/me", headers=override).json()["id"], "C01")
        self.assertEqual(self.client.get("/admin/queue", headers=override).status_code, 403)
        admin = self.auth(sub="subject-admin")
        self.assertEqual(self.client.get("/admin/queue", headers=admin).status_code, 200)
        self.assertEqual(self.client.get("/orders", headers=admin).status_code, 403)
        self.assertEqual(self.client.get("/me", headers=self.auth(sub="admin")).status_code, 403)

    def test_reject_bad_tokens_and_plain_http(self):
        other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        now = int(time.time())
        for overrides in [
            dict(exp=now - 5),
            dict(iat=now + 300),
            dict(iss=ISSUER + "other"),
            dict(aud="different"),
            dict(key=other),
            dict(typ="JWT"),
            dict(kid="unknown"),
            dict(sub=""),
        ]:
            with self.subTest(field=list(overrides)):
                response = self.client.get("/me", headers=self.auth(**overrides))
                self.assertEqual(response.status_code, 401)
        self.assertEqual(self.client.get("http://testserver/me", headers=self.auth()).status_code, 403)

    def test_no_fallback_or_demo(self):
        with transaction(True) as db:
            db.execute(
                "INSERT INTO sessions VALUES (?,?,?)",
                (hashlib.sha256(b"existing").hexdigest(), "admin", time.time() + 600),
            )
        self.client.cookies.set("session", "existing")
        self.assertEqual(self.client.get("/me").status_code, 401)
        self.assertEqual(
            self.client.get("/me", headers={"Authorization": "Bearer invalid"}).status_code, 401
        )
        self.assertEqual(self.client.get("/admin/queue", headers=self.auth()).status_code, 403)
        login = self.client.post("/login", json={"account": "admin", "password": "local-password"})
        self.assertEqual(login.status_code, 403)
        self.assertEqual(self.client.get("/demo/customers").json(), [])
        self.assertEqual(self.client.post("/demo/customers/C01", json={}).status_code, 404)
        with self.assertRaises(RuntimeError):
            seed()

    def test_worker_readiness(self):
        self.assertEqual(self.client.get("/ready").status_code, 503)
        for age, ready in [(0, True), (160, False), (-60, False)]:
            with transaction(True) as db:
                db.execute("INSERT OR REPLACE INTO heartbeat VALUES ('worker',?)", (time.time() - age,))
            response = self.client.get("/ready")
            self.assertEqual(response.status_code, 200 if ready else 503)
            self.assertEqual(response.json(), {"ready": ready})
