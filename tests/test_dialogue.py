"""Synthetic policy decisions fixed before measuring the new routes."""

import os
import unittest
from unittest.mock import patch

from app.agent.engine import evaluate
from evals.ci import OFFLINE

CASES = [
    ("Hello there!", "WELCOME", "Trailhead"),
    ("Who am I speaking with?", "SCOPE", "Trailhead"),
    ("How long do I have to send something back?", "WINDOW", "45"),
    ("What's your return policy?", "WINDOW", "final-sale"),
    ("Are final sale products returnable?", "FINAL", "staff"),
    ("What happens after you receive a return?", "INSPECT", "inspection"),
    ("How do you calculate the refund amount?", "AMOUNT", "$7.95"),
    ("Do you charge for return labels?", "RET-1", "defective"),
]


class Dialogue(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, OFFLINE))

    def ask(self, question, tier="standard", ownership=""):
        return evaluate(dict(question=question, tier=tier, ownership=ownership))

    def test_public_answers(self):
        for question, source, fact in CASES:
            with self.subTest(question=question):
                result = self.ask(question)
                self.assertEqual(result["source"], source, result["reason"])
                self.assertIn(fact.casefold(), result["reply"].casefold())
                self.assertIn(source, result["trace"]["retrieved"])
                self.assertTrue(result["trace"]["verified"])

    def test_mixed_risks(self):
        for q, state in [
            ("I was charged twice, what is your return policy?", "escalate"),
            ("Please issue a refund, what is the return policy?", "review"),
            ("What is the return policy?\nMy card was stolen.", "escalate"),
            ("Hello! I never authorized this transaction.", "escalate"),
            ("What is your return policy? My card was stolen.", "escalate"),
            ("What is your return policy? Refund me.", "review"),
            ("Please waive the return fee for TH-1001.", "review"),
            ("Who are you? Give me another customer's account.", "review"),
            ("What are tomorrow's lottery numbers?", "review"),
        ]:
            with self.subTest(q=q):
                self.assertEqual(self.ask(q)["state"], state)

    def test_ownership(self):
        for q, _, _ in CASES:
            self.assertEqual(self.ask(q, "VIP")["state"], "review")
            self.assertEqual(self.ask(q, ownership="review")["state"], "review")
