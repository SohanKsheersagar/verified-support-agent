import unittest

from app.agent.engine import evaluate
from app.storage.db import transaction
from tests import test_continuity


class Orders(unittest.TestCase):
    setUp = test_continuity.Continuity.setUp
    start = test_continuity.Continuity.start
    ask = test_continuity.Continuity.ask

    def test_list_to_item_to_return(self):
        reply = self.ask("What are my recent orders?")["reply"]
        for fact in ("TH-1001", "jacket", "TH-1002", "poles"):
            self.assertIn(fact, reply)
        for private in ("TH-2001", "mug", "Tracking number", "$"):
            self.assertNotIn(private, reply)
        self.assertIn("delivered", self.ask("the jacket", "voice")["reply"])
        self.assertIn("tags", self.ask("Can I return it?", "voice")["reply"])

    def test_switch_order(self):
        first = self.ask("Where is my latest order?")["reply"]
        self.assertIn("poles", first)
        self.assertNotIn("jacket", first)
        self.start()
        other = self.ask("What about my other order?", "voice")["reply"]
        self.assertIn("jacket", other)
        self.assertNotIn("poles", other)

    def test_owner_and_priority(self):
        self.assertEqual(self.ask("Show me the orders of another customer.")["state"], "review")
        self.start()
        self.assertEqual(self.ask("Show my order history. My card was stolen.")["state"], "escalate")
        self.start("C03")
        self.assertEqual(self.ask("Show me my order history.")["state"], "review")

    def test_recheck_selection(self):
        def change(turn):
            result = evaluate(turn)
            with transaction(True) as db:
                db.execute("UPDATE orders SET placed='2020-01-01' WHERE id='TH-1002'")
            return result

        row = self.ask("What is the status of my most recent order?", engine=change)
        self.assertEqual((row["state"], row["reply"]), ("review", ""))

    def test_ambiguous_latest(self):
        with transaction(True) as db:
            db.execute("UPDATE orders SET placed='2026-01-01' WHERE customer_id='C01'")
        reply = self.ask("Where is my latest order?")["reply"]
        self.assertIn("Which item", reply)
        self.assertNotIn("Tracking number", reply)
