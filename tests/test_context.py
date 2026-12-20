import os
import unittest
from unittest.mock import patch

from app.agent.engine import evaluate
from app.agent.context import covered


class ContextTests(unittest.TestCase):
    def test_complete_question(self):
        source = "PK-101#compatibility"
        self.assertTrue(covered("Which rain cover fits PK-101?", source))
        for q in [
            "Which rain cover fits PK-102?",
            "Does PK-101 have insulation?",
            "Which rain cover fits PK-101? Cancel this order",
        ]:
            self.assertFalse(covered(q, source))

    @patch.dict(os.environ, LLM_PROVIDER="offline", AUTO_REPLY="true", AUTO_MANUALS="true")
    def test_relevant_passage_cannot_authorize_uncovered_claim(self):
        result = evaluate(
            dict(
                question="Does the PK-101 hydration sleeve have insulation to keep water cold?",
                tier="standard",
                ownership="",
            )
        )
        self.assertEqual(result["reason"], "answerability_review")
        self.assertFalse(result["reply"])
        self.assertFalse(result["trace"]["covered"])

    @patch.dict(
        os.environ,
        LLM_PROVIDER="offline",
        AUTO_REPLY="true",
        NLI_SHADOW="true",
        USE_EMBEDDINGS="false",
        USE_PGVECTOR="false",
    )
    @patch("app.agent.grounding.assess", side_effect=RuntimeError("model unavailable"))
    def test_shadow_failure(self, score):
        result = evaluate(
            dict(question="Is return shipping always free?", tier="standard", ownership="")
        )
        self.assertEqual(result["trace"]["grounding"]["status"], "unavailable")
        self.assertEqual(result["state"], "published")

    @patch.dict(os.environ, MANUAL_READER="true")
    @patch("app.agent.context.inspect_span", return_value={"suggested": True, "margin": 20})
    def test_span_is_advisory(self, reader):
        from app.agent.context import sufficient

        trace = {}
        self.assertFalse(
            sufficient(
                "What is the max load of PK-101?",
                {"id": "PK-101#specs", "answer": "This backpack weighs 375 g."},
                trace,
            )
        )
        self.assertTrue(trace["answerability"]["suggested"])

    def test_family_and_attribute_scope(self):
        self.assertTrue(covered("What rain cover should I buy for my PK-101?", "PK-101#compatibility"))
        self.assertTrue(
            covered(
                "Which liner fits the Alpine rain jacket Alder XS?",
                "JK-101#compatibility",
                "Alpine rain jacket Alder XS",
            )
        )
        for question, source in [
            ("What rain cover should I buy for my PK-101?", "PK-101#specs"),
            ("Which liner fits PK-101?", "PK-101#compatibility"),
            ("How much does PK-101 weigh fully loaded?", "PK-101#specs"),
            ("Which lid fits my MG-102 and MG-101?", "MG-101#compatibility"),
            ("What rain cover fits PK-101? Give me a refund too.", "PK-101#compatibility"),
        ]:
            self.assertFalse(covered(question, source))
