"""Real thread boundaries and owner-scoped handoffs between chat and speech."""

import os
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from app.api.threads import Turn, create, submit, history
from app.agent.engine import evaluate
from app.storage.accounts import seed
from app.storage.db import transaction
from app.worker import process_one
from evals.ci import OFFLINE


class Continuity(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, OFFLINE, DATABASE_URL="", SUPPORT_DB=tmp + "/db"))
        seed()
        self.start()

    def start(self, owner="C01"):
        self.user = {"id": owner}
        self.thread = create(self.user)["id"]

    def ask(self, text, channel="text", engine=evaluate):
        data = Turn(text=text, channel=channel, message_id=uuid4().hex)
        key = submit(self.thread, data, self.user)
        self.assertTrue(process_one(engine))
        row = history(self.thread, self.user)[-1]
        self.assertEqual(key["id"], row["id"])
        return row

    def test_chat_call_and_fresh_thread(self):
        choices = self.ask("Where is my order?")["reply"]
        self.assertIn("Alpine rain jacket", choices)
        self.assertNotIn("Camp mug", choices)
        self.assertIn("delivered", self.ask("The jacket", "voice")["reply"])
        with transaction(True) as db:
            db.execute("UPDATE turns SET created=created-86400,finished=finished-86400")
        self.start()
        self.assertIn("Trailhead", self.ask("Hi", "voice")["reply"])
        reply = self.ask("Can I return it?", "voice")["reply"]
        self.assertIn("Alpine rain jacket", reply)
        self.assertNotIn("daypack", reply)

    def test_product_across_sessions_and_owner_isolation(self):
        self.ask("Which rain cover fits PK-101?")
        self.start("C02")
        self.assertFalse(self.ask("How do I clean it?", "voice")["source"])
        self.start()
        self.assertEqual(self.ask("How do I clean it?", "voice")["source"], "PK-101#care")

    def test_fresh_store_and_priority(self):
        self.ask("Where is my order TH-1002?")
        self.start()
        with transaction(True) as db:
            db.execute("UPDATE order_lines SET status='In transit' WHERE order_id='TH-1002'")
        self.assertIn("on the way", self.ask("Where is it?", "voice")["reply"])
        self.assertEqual(self.ask("Where is it? My card was stolen.", "voice")["state"], "escalate")

    def test_disputed_parent_at_commit(self):
        first = self.ask("Where is my order TH-1002?")
        self.start()

        def change(turn):
            result = evaluate(turn)
            self.assertEqual(result["trace"]["memory"]["from_turn"], first["id"])
            with transaction(True) as db:
                db.execute("INSERT INTO reply_feedback VALUES (?, 'incorrect', 1)", (first["id"],))
            return result

        self.assertEqual(self.ask("Where is it?", engine=change)["state"], "review")

    def test_pending_investigation(self):
        self.ask("My order arrived yesterday, but one thing is missing, and the other one is broken.")
        self.start()
        self.assertIn("Which item arrived damaged", self.ask("The daypack", "voice")["reply"])

    def test_named_item_without_number(self):
        reply = self.ask("Where is my jacket?", "voice")["reply"]
        self.assertIn("Alpine rain jacket", reply)
        self.assertNotIn("daypack", reply)
        self.assertIn("unused with tags", self.ask("Is it eligible for return?")["reply"])
        self.assertIn("daypack", self.ask("Can I return my daypack?")["reply"])

    def test_older_thread_cannot_reach_forward(self):
        before = self.thread
        self.start()
        self.ask("Which rain cover fits PK-101?")
        self.thread = before
        self.assertFalse(self.ask("How do I clean it?")["source"])

    def test_general_policy_is_a_side_question(self):
        self.ask("Where is my jacket?")
        self.assertEqual(
            self.ask("How long is the return window? Who pays for return shipping?")["source"],
            "WINDOW+RET-1",
        )
        answer = self.ask("Can I return it?", "voice")["reply"]
        self.assertIn("rain jacket", answer)
        self.assertNotIn("daypack", answer)

    def test_expired_session_cannot_supply_item(self):
        self.ask("Where is my jacket?")
        with transaction(True) as db:
            db.execute("UPDATE turns SET created=created-180000,finished=finished-180000")
        self.start()
        self.assertIn("Which order", self.ask("Can I return it?", "voice")["reply"])
