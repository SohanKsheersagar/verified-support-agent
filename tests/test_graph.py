"""Exercise LangGraph through HTTP and the fenced SQL worker with no hosted calls."""

import json
import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.agent.engine import evaluate
from app.knowledge.passages import article
from app.llm.gateway import generate
from app.main import app
from app.storage.accounts import seed
from app.storage.db import transaction
from app.worker import process_one

QUESTION = "Which cover fits PK-101 in a downpour?"
SOURCE = "PK-101#compatibility"


class GraphIntegration(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = patch.dict(
            os.environ,
            DATABASE_URL="",
            SUPPORT_DB=folder.name + "/graph.db",
            AUTO_REPLY="true",
            AUTO_MANUALS="true",
            USE_PGVECTOR="false",
            HF_HUB_OFFLINE="1",
            LLM_PROVIDER="offline",
        )
        env.start()
        self.addCleanup(env.stop)
        self.passwords = dict(seed())
        self.client = TestClient(app, headers={"X-Support": "1"})
        self.addCleanup(self.client.close)
        self.login("C01")
        self.thread = "/threads/" + self.post("/threads", {})["id"]

    def login(self, key):
        self.post("/login", dict(account=key, password=self.passwords[key]))

    def post(self, path, data, expected=200):
        response = self.client.post(path, json=data)
        self.assertEqual(response.status_code, expected, response.text[:120])
        return response.json()

    def ask(self, text=QUESTION, engine=evaluate):
        message = self.post(self.thread + "/turns", dict(message_id="m1", text=text), 202)
        self.detail = "/admin/turns/" + message["id"]
        self.assertTrue(process_one(engine))
        turn = self.client.get(self.thread).json()[0]
        self.assertNotIn("trace", turn)
        self.assertNotIn("draft", turn)
        return turn

    def test_verified_manual_source(self):
        turn = self.ask()
        self.assertEqual((turn["state"], turn["source"]), ("published", SOURCE))
        self.assertIn("Cloud C12", turn["reply"])
        citation = self.client.get("/articles/PK-101%23compatibility")
        self.assertEqual(citation.status_code, 200)
        self.assertIn(turn["reply"], citation.text)
        self.assertEqual(self.client.get("/articles/STAFF-QA%23inspection").status_code, 404)
        self.login("admin")
        trace = self.client.get(self.detail).json()["trace"]
        self.assertEqual(trace["path"], ["route", "manuals", "draft", "verify"])
        self.assertEqual(trace["ranking"][0]["id"], SOURCE)
        self.assertTrue(trace["verified"])

    def test_durable_staff_resume(self):
        os.environ["AUTO_MANUALS"] = "false"
        with patch("app.agent.engine.generate", wraps=generate) as draft:
            turn = self.ask()
            self.assertEqual((turn["state"], turn["reply"]), ("review", ""))
            with transaction() as db:
                self.assertEqual(len(db.all("SELECT turn_id FROM graph_pauses")), 1)
            self.login("admin")
            detail = self.client.get(self.detail).json()
            self.assertTrue(detail["trace"]["interrupted"])
            self.assertEqual(detail["manual_candidates"][0]["source"], SOURCE)
            decision = dict(
                reply="Choose the Cloud C12 series.",
                revision=detail["revision"],
                reason="Checked the manual.",
            )
            self.post(self.detail + "/review", decision)
            self.post(self.detail + "/review", decision, 409)
            self.assertTrue(self.client.get(self.detail).json()["trace"]["resumed"])
            draft.assert_called_once()
        with transaction() as db:
            self.assertEqual(db.all("SELECT turn_id FROM graph_pauses"), [])
        self.login("C01")
        published = self.client.get(self.thread).json()[0]
        self.assertTrue(published["human"])
        self.assertEqual(published["reply"], decision["reply"])

    def test_changed_evidence_at_commit(self):
        changed = article(SOURCE) | {"version": "0" * 64}
        with patch("app.knowledge.passages.article", return_value=changed) as recheck:
            turn = self.ask()
            recheck.assert_called_once_with(SOURCE)
        self.assertEqual((turn["state"], turn["source"], turn["reply"]), ("review", "", ""))

    def test_priority_over_product(self):
        with patch("app.agent.engine.generate") as draft:
            turn = self.ask("Which cover fits PK-101? I was charged twice.")
            self.assertEqual((turn["state"], turn["reply"]), ("escalate", ""))
            draft.assert_not_called()

    def test_unverified_paraphrase_stays_with_staff(self):
        os.environ.update(LLM_PROVIDER="langchain", LLM_MODEL="openai:mock")
        source = article(SOURCE)
        text = "You can use a Cloud C12 cover for this pack."
        proposal = dict(
            answerable=True, source=SOURCE, version=source["version"], quote=source["answer"], draft=text
        )
        with patch(
            "app.llm.langchain_chat.invoke", return_value=(json.dumps(proposal), 190, 112)
        ) as provider:
            turn = self.ask()
            provider.assert_called_once()
        self.assertEqual((turn["state"], turn["reply"]), ("review", ""))
        self.login("admin")
        detail = self.client.get(self.detail).json()
        self.assertEqual(detail["draft"], text)
        self.assertFalse(detail["trace"]["verified"])
