"""Policy, isolation and publication checks for planned tool calls."""

import unittest

from app.agent.engine import evaluate
from app.storage.db import transaction
from tests import test_investigation, test_memory

COMPOSITE = "Where is my order TH-1001? Can I return it?"


class PlannerSafety(unittest.TestCase):
    setUp = test_memory.MemoryTests.setUp
    ask = test_memory.MemoryTests.ask

    def test_payment_then_urgent_reuses_ticket(self):
        held = self.ask("Where is my order TH-1001? Please issue a refund for my purchase.")
        self.assertEqual((held["state"], held["reply"]), ("review", ""))
        urgent = self.ask(
            "Where is my order TH-1001? I never authorized this transaction on my account."
        )
        self.assertEqual((urgent["state"], urgent["reply"]), ("escalate", ""))
        later = self.ask(COMPOSITE)
        self.assertEqual((later["state"], later["reply"]), ("escalate", ""))
        with transaction() as db:
            tickets = db.all("SELECT ticket_id FROM ticket_turns")
            self.assertEqual(len(tickets), 3)
            self.assertEqual(len({row["ticket_id"] for row in tickets}), 1)
            self.assertEqual(db.one("SELECT priority FROM support_tickets")["priority"], "urgent")
            self.assertFalse(db.one("SELECT id FROM service_cases WHERE line_id='TH-1001-1'"))

    def test_pending_order_does_not_cross_threads_or_accounts(self):
        prompt = self.ask("Where is my order? Can I return it?")
        self.assertIn("Which order", prompt["reply"])
        unrelated = self.ask("TH-1001", thread="two")
        self.assertNotIn("Alpine rain jacket", unrelated["reply"])
        foreign = self.ask("TH-2001")
        for private in ("Camp mug", "Summit fleece", "TRK-TH-2001"):
            self.assertNotIn(private, str(foreign))

    def test_secondary_evidence_change_blocks_entire_reply(self):
        proposed = []

        def change_return_policy(turn):
            result = evaluate(turn)
            proposed.append(result)
            with transaction(True) as db:
                db.execute("UPDATE order_lines SET final_sale=1 WHERE id='TH-1001-1'")
            return result

        committed = self.ask(COMPOSITE, engine=change_return_policy)
        self.assertEqual(proposed[0]["state"], "published")
        self.assertIn("Tracking number", proposed[0]["reply"])
        self.assertIn("return", proposed[0]["reply"].lower())
        self.assertEqual((committed["state"], committed["reply"]), ("review", ""))
        with transaction() as db:
            self.assertTrue(
                db.one("SELECT ticket_id FROM ticket_turns WHERE turn_id=?", (committed["id"],))
            )

    def test_manual_interruption_preserves_delivery_question(self):
        self.assertIn("Which item was missing", self.ask(test_investigation.START)["reply"])
        answer = self.ask(test_memory.COVER)
        self.assertEqual(answer["source"], "PK-101#compatibility")
        self.assertIn("Cloud C12", answer["reply"])
        self.assertIn("Which item arrived damaged", self.ask("The daypack")["reply"])
