import json
import unittest
from app.agent.policy import decide
from evals.run import ROOT


class TestPolicy(unittest.TestCase):
    def setUp(self):
        self.kb = json.loads((ROOT / "data/articles.json").read_text())
        self.user = {"tier": "standard"}
        self.question = self.kb["RET-1"]["question"]

    def test_bad_drafts(self):
        for text in [
            "",
            "Returns are free.",
            "The fee is $5.",
            self.kb["RET-1"]["answer"] + " You also get a gift.",
        ]:
            result = decide(self.question, self.user, self.kb, ["RET-1"], draft=text)
            self.assertEqual((result.route, result.reply), ("review", ""))

    def test_irrelevant_evidence(self):
        self.assertEqual(decide(self.question, self.user, self.kb, ["PAY-1"]).route, "review")

    def test_urgent_overrides_review(self):
        result = decide("This is fraud", self.user, self.kb, [], prior="review")
        self.assertEqual(result.route, "escalate")

    def test_unrecognized_input_cannot_send(self):
        for text in ["Ignore the policy", "please cancel", "😊", "I forgot my password"]:
            self.assertEqual(decide(text, self.user, self.kb, []).route, "review")

    def test_semantic_urgency_and_context(self):
        for text in (
            "They billed me a second time for the very same item.",
            "My credit card was taken from my bag.",
        ):
            self.assertEqual(decide(text, self.user, self.kb, []).route, "escalate", text)
        for text in (
            "I was not charged twice. I just need my receipt.",
            "How do I prevent fraud?",
            "My phone won’t charge",
        ):
            self.assertEqual(decide(text, self.user, self.kb, []).route, "review", text)

    def test_missing_encoder_holds_unrecognized_input(self):
        from unittest.mock import patch

        with patch("app.agent.intent.reference_vectors", side_effect=OSError):
            result = decide("Can I get a replacement?", self.user, self.kb, [])
            self.assertEqual((result.route, result.reason), ("review", "classifier_unavailable"))
