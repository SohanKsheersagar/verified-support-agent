import unittest
from unittest.mock import patch

from app.agent.engine import evaluate
from app.storage.db import transaction
from tests import test_memory

BOTH = "Where is my order and can I return it?"


class PlannerTests(unittest.TestCase):
    setUp = test_memory.MemoryTests.setUp
    ask = test_memory.MemoryTests.ask

    def test_item_after_interruption(self):
        self.assertIn("Which order", self.ask(BOTH)["reply"])
        self.assertIn("Cloud C12", self.ask(test_memory.COVER)["reply"])
        result = self.ask("The jacket")
        self.assertIn("Tracking number", result["reply"])
        self.assertIn("return", result["reply"])
        self.assertNotIn("daypack", result["reply"])
        self.assertEqual(result["trace"]["path"], ["route", "store", "store"])

    def test_resume_after_order_number(self):
        self.ask(BOTH)
        result = self.ask("TH-1001")
        self.assertEqual(result["trace"]["next_step"], "answer")
        self.assertIn("Tracking number", result["reply"])
        self.assertIn("return", result["reply"])

    def test_two_orders(self):
        result = self.ask("Can I return my order TH-1001 and where is my order TH-1002?")
        self.assertIn("Canyon trekking poles", result["reply"])
        self.assertIn("return", result["reply"])
        self.assertEqual([c["order_id"] for c in result["trace"]["checks"]], ["TH-1001", "TH-1002"])

    def test_failed_refund_expands_plan(self):
        with transaction(True) as db:
            db.execute("UPDATE threads SET customer_id='C05' WHERE id='one'")
        result = self.ask("Where is my refund TH-5001?")
        self.assertEqual(result["reason"], "failed_refund")
        self.assertFalse(result["reply"])
        self.assertEqual(
            [c["intent"] for c in result["trace"]["checks"]],
            ["refund_status", "order_status", "return_check"],
        )

    def test_mixed_manual(self):
        with patch("app.agent.engine.generate") as provider:
            result = self.ask(
                "Where is my order TH-1001 and what rain cover should I buy for my PK-101?"
            )
            provider.assert_not_called()
        self.assertEqual(result["state"], "review")
        self.assertIn("PK-101#compatibility", result["trace"]["retrieved"])
        self.assertEqual(result["trace"]["checks"][0]["order_id"], "TH-1001")

    def test_changed_parent(self):
        first = self.ask(BOTH)

        def mutate(turn):
            result = evaluate(turn)
            with transaction(True) as db:
                db.execute("UPDATE turns SET trace='{}' WHERE id=?", (first["id"],))
            return result

        self.assertEqual(self.ask("The jacket", engine=mutate)["state"], "review")

    def test_actions_are_investigated_without_execution(self):
        with transaction() as db:
            before = db.all("SELECT id FROM service_cases")
        for thread, question, action, count in (
            ("one", "Please cancel my order TH-1002", "cancellation", 1),
            ("two", "Can I exchange this for a different size? TH-1001", "exchange", 2),
        ):
            result = self.ask(question, thread=thread)
            self.assertEqual(result["state"], "review")
            self.assertIn(action, result["trace"]["plan"]["actions"])
            self.assertEqual(len(result["trace"]["checks"]), count)
        with transaction() as db:
            self.assertEqual(db.all("SELECT id FROM service_cases"), before)

    def test_switch_item_then_pronoun(self):
        self.ask("Where is my order?")
        self.assertIn("daypack", self.ask("The daypack")["reply"])
        result = self.ask("What about the jacket?")
        self.assertIn("Alpine rain jacket", result["reply"])
        follow = self.ask("Can I return it?")
        self.assertIn("Alpine rain jacket", follow["reply"])
        self.assertNotIn("daypack", follow["reply"])

    def test_ambiguous_multi_order_pronoun(self):
        self.ask("Can I return my order TH-1001 and where is my order TH-1002?")
        self.assertIn("Which order", self.ask("Can I return that order?")["reply"])

    def test_no_session_keeps_complete_hold_contract(self):
        result = evaluate(dict(question="Where is my order? Can I return it?", tier="standard", ownership=""))
        self.assertEqual((result["state"], result["reply"], result["source"]), ("review", "", ""))
        self.assertNotIn("checks", result["trace"])

    def test_named_item_needs_no_extra_question(self):
        result = self.ask("Can I return my jacket?")
        self.assertIn("Alpine rain jacket", result["reply"])
        self.assertNotIn("daypack", result["reply"])
        self.assertEqual(result["trace"]["lookup"]["records"], ["TH-1001-1"])
