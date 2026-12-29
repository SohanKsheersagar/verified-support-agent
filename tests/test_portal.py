import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.storage.accounts import provision
from app.storage.db import initialize, transaction
from app.main import app


class Portal(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(
            os.environ,
            SUPPORT_DB=tmp.name + "/demo.db",
            DATABASE_URL="",
            AUTO_REPLY="false",
            LLM_PROVIDER="offline",
            GEMINI_API_KEY="",
            USE_PGVECTOR="false",
            USE_EMBEDDINGS="false",
        )
        env.start()
        self.addCleanup(env.stop)
        initialize()
        with transaction(True) as db:
            for name in ["ada", "lin", "staff"]:
                provision(
                    db, name, name, "standard", "staff" if name == "staff" else "customer", "test123"
                )
        self.client = TestClient(app, headers={"X-Support": "1"})
        self.addCleanup(self.client.close)
        self.login("ada")
        self.path = "/threads/" + self.client.post("/threads").json()["id"]
        self.body = {"text": "Is return shipping always free?", "message_id": "m1"}

    def login(self, name):
        self.assertEqual(
            self.client.post("/login", json={"account": name, "password": "test123"}).status_code, 200
        )

    def test_access(self):
        self.assertEqual(
            self.client.post("/threads", headers={"Origin": "https://evil.invalid"}).status_code, 403
        )
        self.login("lin")
        self.assertEqual(self.client.get(self.path).status_code, 404)
        self.assertEqual(self.client.post(self.path + "/turns", json=self.body).status_code, 404)
        self.login("staff")
        self.assertEqual(self.client.get(self.path).status_code, 403)
        self.client.post("/logout")
        self.assertEqual(self.client.get("/threads").status_code, 401)

    def test_duplicate(self):
        url = self.path + "/turns"
        first = self.client.post(url, json=self.body)
        self.assertEqual(first.status_code, 202)
        self.assertEqual(first.json(), self.client.post(url, json=self.body).json())
        for changed in [{"message_id": "m2"}, {"text": "changed"}]:
            self.assertEqual(self.client.post(url, json=self.body | changed).status_code, 409)
        self.assertNotIn("draft", self.client.get(self.path).json()[0])

    def test_redaction(self):
        self.client.post(self.path + "/turns", json=self.body | {"text": "my OTP is 123456"})
        self.assertNotIn("123456", self.client.get(self.path).text)

    def test_review(self):
        from app.worker import process_one

        id = self.client.post(self.path + "/turns", json=self.body).json()["id"]
        self.assertTrue(process_one())
        self.assertEqual(self.client.get("/admin/queue").status_code, 403)
        row = self.client.get(self.path).json()[0]
        self.assertEqual((row["state"], row["reply"]), ("review", ""))
        self.login("staff")
        self.assertEqual(self.client.get("/admin/queue").json()["counts"], {"review": 1})
        path = "/admin/turns/" + id
        info = self.client.get(path).json()
        self.assertTrue(info["trace"]["verified"])
        data = dict(revision=info["revision"], reply=info["draft"], reason="Checked article")
        self.assertEqual(self.client.post(path + "/review", json=data).status_code, 200)
        self.assertEqual(self.client.post(path + "/review", json=data).status_code, 409)
        self.login("ada")
        row = self.client.get(self.path).json()[0]
        self.assertTrue(row["human"])
        self.assertEqual(row["reply"], data["reply"])

    def test_verified_then_payment(self):
        from app.worker import process_one

        os.environ["AUTO_REPLY"] = "true"
        for i, (question, state) in enumerate(
            [
                ("help", "published"),
                (self.body["text"], "published"),
                ("Refund me", "review"),
                ("I was charged twice", "escalate"),
            ]
        ):
            self.client.post(self.path + "/turns", json=dict(message_id=str(i), text=question))
            self.assertTrue(process_one())
            row = self.client.get(self.path).json()[-1]
            self.assertEqual(row["state"], state)
            if i == 1:
                self.assertIn("$7.95", self.client.get("/articles/" + row["source"]).text)

    def test_voice_access(self):
        from app.worker import process_one

        headers = {"Content-Type": "application/octet-stream"}
        url = "/voice/transcribe"
        self.assertEqual(self.client.post(url, content=bytes(9000), headers=headers).status_code, 422)
        self.assertEqual(self.client.post(url, content=bytes(960002), headers=headers).status_code, 413)
        with patch.dict(os.environ, VOICE_BACKEND="cpp", WHISPER_CPP_MODEL="no-model.bin"):
            self.assertEqual(self.client.post(url, content=b"x" * 9000, headers=headers).status_code, 503)
        with patch("app.api.voice.transcribe", return_value="Help"):
            self.assertEqual(
                self.client.post(url, content=b"x" * 9000, headers=headers).json(), {"text": "Help"}
            )
        turn = self.client.post(
            self.path + "/turns", json=dict(text="Help", channel="voice", message_id="v")
        ).json()
        play = "/voice/play/" + turn["id"]
        with patch("app.api.voice.synthesize", return_value=b"wav") as speech:
            self.assertEqual(self.client.post(play).status_code, 404)
            process_one()
            self.assertEqual(self.client.post(play).content, b"wav")
            self.login("lin")
            self.assertEqual(self.client.post(play).status_code, 404)
            speech.assert_called_once_with("What do you need help with?")

    def test_code_never_saved_or_forwarded(self):
        from app.worker import process_one

        os.environ["LLM_PROVIDER"] = "gemini"
        with patch("app.agent.engine.generate") as model:
            self.client.post(
                self.path + "/turns", json=dict(message_id="a", text="My one-time code is 123456")
            )
            process_one()
            model.assert_not_called()
        with transaction() as db:
            row = db.one("SELECT * FROM turns")
            self.assertNotIn("123456", str(row))
            self.assertEqual(row["state"], "escalate")

    def test_explicit_release(self):
        from app.worker import process_one

        os.environ["AUTO_REPLY"] = "true"
        for i, q in enumerate(["Can I get a refund?", self.body["text"], self.body["text"]]):
            key = self.client.post(self.path + "/turns", json=dict(message_id=str(i), text=q)).json()[
                "id"
            ]
            process_one()
            self.assertEqual(
                self.client.get(self.path).json()[-1]["state"], "published" if i == 2 else "review"
            )
            if i < 2:
                self.login("staff")
                url = "/admin/turns/" + key
                data = dict(
                    revision=self.client.get(url).json()["revision"],
                    reply="Thanks",
                    reason="Checked",
                    release=i == 1,
                )
                self.assertEqual(self.client.post(url + "/review", json=data).status_code, 200)
                self.login("ada")

    def test_feedback_is_owner_scoped_and_replaces_one_vote(self):
        from app.worker import process_one

        os.environ["AUTO_REPLY"] = "true"
        turn = self.client.post(self.path + "/turns", json=self.body).json()["id"]
        url = self.path + "/turns/" + turn + "/feedback"
        data = {"rating": "incorrect"}
        self.assertEqual(self.client.post(url, json=data).status_code, 404)
        self.assertTrue(process_one())
        self.assertEqual(self.client.post(url, json={"rating": "anything"}).status_code, 422)
        for rating in ("helpful", "incorrect", "incorrect"):
            response = self.client.post(url, json={"rating": rating})
            self.assertEqual(response.json(), {"rating": rating})
        self.assertEqual(self.client.get(self.path).json()[0]["rating"], "incorrect")
        self.login("lin")
        self.assertEqual(self.client.post(url, json=data).status_code, 404)
        self.login("staff")
        self.assertEqual(self.client.post(url, json=data).status_code, 403)
        queue = self.client.get("/admin/queue").json()
        self.assertEqual(queue["turns"][0]["rating"], "incorrect")
        self.assertEqual(queue["feedback"], {"incorrect": 1})
