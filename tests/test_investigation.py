import unittest

from app.agent.engine import evaluate
from app.storage.db import transaction
from tests import test_memory

START = "My order arrived yesterday, but one thing is missing, and the other one is broken."


class InvestigationTests(unittest.TestCase):
    setUp = test_memory.MemoryTests.setUp
    ask = test_memory.MemoryTests.ask

    def test_two_problems(self):
        first = self.ask(START)
        self.assertIn("Which item was missing", first["reply"])
        second = self.ask("The daypack")
        self.assertIn("Which item arrived damaged", second["reply"])
        third = self.ask("The jacket")
        self.assertIn("on the way", third["reply"])
        self.assertIn("Alpine rain jacket", third["reply"])
        last = self.ask("The zipper is stuck")
        self.assertEqual(last["state"], "review")
        report = last["trace"]["investigation"]
        self.assertEqual(report["issues"], {"damaged": "Alpine rain jacket", "missing": "Trail daypack"})
        self.assertEqual(len(report["notes"]), 4)
        self.assertEqual(report["pending"], "")
        self.assertEqual(self.ask("Please replace it")["trace"]["ticket_id"], last["trace"]["ticket_id"])

    def test_both_in_one_reply_and_priority(self):
        self.ask(START)
        reply = self.ask("The daypack is missing and the jacket is broken.")
        self.assertIn("What went wrong", reply["reply"])
        self.assertEqual(self.ask("I am reporting fraud.")["state"], "escalate")

    def test_cross_account_and_stale(self):
        def changed(turn):
            result = evaluate(turn)
            with transaction(True) as db:
                db.execute("UPDATE order_lines SET status='Processing' WHERE id='TH-1001-2'")
            return result

        stale = self.ask(START, engine=changed)
        self.assertEqual(stale["reason"], "Publication evidence unavailable")
        self.assertFalse(stale["reply"])
        foreign = self.ask(START + " TH-2001", thread="two")
        self.assertNotIn("Camp mug", str(foreign))
        self.assertEqual(foreign["state"], "review")

    def test_resume_after_tracking_and_overnight(self):
        self.ask(START)
        self.assertIn("Tracking number", self.ask("Where is my order TH-1001?")["reply"])
        self.n += 86400
        self.assertIn("Which item arrived damaged", self.ask("daypack")["reply"])
        self.assertNotIn("investigation", self.ask("jacket", thread="two")["trace"])

    def test_conflict_and_negation(self):
        self.assertNotIn("investigation", self.ask("My item is not missing.")["trace"])
        conflict = self.ask("The jacket is missing and the jacket is broken", thread="two")
        self.assertEqual(conflict["reason"], "conflicting_items")

    def test_fresh_named_report(self):
        reply = self.ask("The daypack was missing and the jacket was broken")
        self.assertIn("What went wrong", reply["reply"])
        self.assertEqual(self.ask("I want my money back for this order.")["state"], "review")

    def test_disambiguate_order(self):
        with transaction(True) as db:
            db.execute(
                "UPDATE order_lines SET delivered='2026-01-01', status='Delivered' WHERE id='TH-1002-1'"
            )
        self.assertIn("Which order", self.ask(START)["reply"])
        self.assertIn("Which item was missing", self.ask("TH-1001")["reply"])
        self.assertIn(
            "What went wrong", self.ask("The jacket is broken and the daypack is missing")["reply"]
        )

    def test_no_progress_goes_to_staff(self):
        self.ask(START)
        held = self.ask("I don't know.")
        self.assertEqual(held["state"], "review")
        self.assertEqual(held["trace"]["investigation"]["pending"], "missing")
        self.assertIn("ticket_id", held["trace"])
