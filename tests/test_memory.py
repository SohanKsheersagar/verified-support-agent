import json
import os
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from app.agent.engine import evaluate
from app.agent.memory import follow_up, MAX_GAP
from app.storage.accounts import seed
from app.storage.db import transaction
from app.worker import process_one

COVER = "Which cover fits PK-101 in a downpour?"


class MemoryTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(
            patch.dict(
                os.environ,
                DATABASE_URL="",
                SUPPORT_DB=folder + "/test.db",
                AUTO_REPLY="true",
                AUTO_MANUALS="true",
                LLM_PROVIDER="offline",
                USE_PGVECTOR="false",
                MANUAL_PGVECTOR="false",
                MANUAL_READER="false",
                HF_HUB_OFFLINE="1",
            )
        )
        seed()
        with transaction(True) as db:
            for key in ["one", "two"]:
                db.execute("INSERT INTO threads(id,customer_id,created) VALUES (?,'C01',0)", (key,))
        self.n = 0

    def ask(self, question, thread="one", engine=evaluate):
        self.n += 1
        turn = uuid4().hex
        with transaction(True) as db:
            db.execute(
                """INSERT INTO turns(id,thread_id,message_id,question,channel,created)
                VALUES (?,?,'m'||?,?,'text',?)""",
                (turn, thread, str(self.n), question, self.n),
            )
        self.assertTrue(process_one(engine))
        with transaction() as db:
            row = db.one("SELECT * FROM turns WHERE id=?", (turn,))
        row["trace"] = json.loads(row["trace"])
        return row

    def test_product_and_override(self):
        initial = self.ask(COVER)
        result = self.ask("How do I clean it?")
        self.assertEqual(result["source"], "PK-101#care")
        self.assertEqual(result["question"], "How do I clean it?")
        self.assertEqual(result["trace"]["memory"]["from_turn"], initial["id"])
        other = self.ask("How do I clean PK-104?")
        self.assertNotIn("memory", other["trace"])
        self.assertEqual(other["source"], "PK-104#care")

    def test_store(self):
        self.assertIn("Which order", self.ask("Where is my order?")["reply"])
        self.assertIn("Alpine rain jacket", self.ask("TH-1001")["reply"])
        check = self.ask("Where is the refund for that order?")
        self.assertEqual(check["trace"]["lookup"]["order_id"], "TH-1001")
        ambiguous = self.ask("Can I return it?")
        self.assertNotIn("memory", ambiguous["trace"])
        self.assertIn("Which order", ambiguous["reply"])
        self.assertIn("couldn’t match", self.ask("Where is my order TH-2001?")["reply"])

    def test_scope_and_expiry(self):
        self.ask(COVER)
        for customer, thread, created in [
            ("C02", "one", 2),
            ("C01", "two", 2),
            ("C01", "one", MAX_GAP + 2),
        ]:
            trace = {}
            turn = dict(
                thread_id=thread, customer_id=customer, created=created, question="How do I clean it?"
            )
            follow_up(turn, "uncertain", trace)
            self.assertNotIn("memory", trace)
        self.assertEqual(self.ask("How do I clean it? I was charged twice.")["state"], "escalate")

    def test_stale_at_commit(self):
        first = self.ask(COVER)

        def change(turn):
            result = evaluate(turn)
            with transaction(True) as db:
                db.execute("UPDATE turns SET trace='{}' WHERE id=?", (first["id"],))
            return result

        result = self.ask("How do I clean it?", engine=change)
        self.assertEqual((result["state"], result["reply"]), ("review", ""))
