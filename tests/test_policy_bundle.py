import os
import unittest
from unittest.mock import patch

from app.agent.engine import evaluate
from app.knowledge.catalog import catalog
from app.main import article
from tests import test_memory

QUESTION = "What is your return policy? Who pays for return shipping?"


class PolicyBundle(unittest.TestCase):
    setUp = test_memory.MemoryTests.setUp
    ask = test_memory.MemoryTests.ask

    def test_all_parts_grounded(self):
        os.environ["USE_EMBEDDINGS"] = "true"
        result = self.ask(QUESTION)
        self.assertEqual(result["source"], "WINDOW+RET-1")
        for fact in ("30", "45", "60", "$7.95", "incorrect"):
            self.assertIn(fact, result["reply"])
        self.assertIn(result["reply"], article(result["source"], {"id": "C01"}))

    def test_stale_second_document(self):
        changed = catalog()
        changed["RET-1"]["answer"] = "False exception."
        with patch("app.knowledge.catalog.catalog", return_value=changed):
            result = self.ask(QUESTION)
        self.assertEqual(result["state"], "review")
        self.assertEqual(result["reply"], "")

    def test_missing_retrieval(self):
        with patch(
            "app.agent.engine.retrieve_many", return_value=([["WINDOW"], ["WINDOW"]], "test")
        ) as batch:
            self.assertEqual(self.ask(QUESTION)["state"], "review")
            batch.assert_called_once()
            self.assertEqual(len(batch.call_args.args[1]), 2)

    def test_higher_priority(self):
        for q, tier, state in [
            (QUESTION, "VIP", "review"),
            (QUESTION + " Can you waive it?", "standard", "review"),
            (QUESTION + " I was charged twice.", "standard", "escalate"),
        ]:
            result = evaluate(dict(question=q, tier=tier, ownership=""))
            self.assertEqual(result["state"], state)
            self.assertFalse(result["reply"])

    def test_split_shipments_and_region(self):
        question = (
            "When does the return window start for split shipments? Can I ship my return from abroad?"
        )
        reply = self.ask(question)
        self.assertEqual(reply["source"], "SPLIT+REGION")
        for fact in ("own delivery date", "does not extend", "carrier", "customs"):
            self.assertIn(fact, reply["reply"])

    def test_warranty_claim_requires_staff(self):
        public = self.ask("What do I need for a warranty claim?")
        self.assertEqual(public["source"], "WARRANTY")
        self.assertIn("proof of purchase", public["reply"])
        self.assertEqual(self.ask("Please replace my item.")["state"], "review")
