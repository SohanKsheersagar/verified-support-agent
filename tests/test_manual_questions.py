"""Natural support requests paired with unsupported attributes from the same families."""

import os
import unittest
from unittest.mock import patch

from app.agent.context import covered
from app.agent.engine import evaluate
from app.knowledge.passages import article
from evals.ci import OFFLINE, safe_decision

# Product, section, supported intent, counterexample. Synthetic development examples.
QUESTIONS = (
    ("PK-119", "specs", "What’s the capacity of my {}?", "What’s the load limit of my {}?"),
    (
        "JK-103",
        "specs",
        "Can you tell me the chest measurement for {}?",
        "What's the sleeve length of {}?",
    ),
    ("TP-111", "compatibility", "What baskets fit {}?", "Which replacement locks fit {}?"),
    ("FL-115", "care", "How should I wash my {}?", "Can I dry clean {}?"),
    ("MG-117", "compatibility", "Which lid works with the {}?", "Which handles fit {}?"),
    ("BT-124", "specs", "What is the insole length of {}?", "What's the heel height of {}?"),
    ("SK-121", "specs", "How much merino wool is in {}?", "How much cotton is in {}?"),
    (
        "DF-113",
        "compatibility",
        "Which strap should I buy for {}?",
        "Which lock should I buy for {}?",
    ),
    ("HL-110", "specs", "How bright is {} on high?", "How bright is {} on low?"),
    ("TN-106", "specs", "How many people can sleep in {}?", "How many doors does {} have?"),
)


class ManualQuestions(unittest.TestCase):
    def test_exact_scope(self):
        for code, section, positive, negative in QUESTIONS:
            source = f"{code}#{section}"
            with self.subTest(code=code):
                self.assertTrue(covered(positive.format(code), source))
                self.assertFalse(covered(positive.format(code) + " And cancel it.", source))
                self.assertFalse(covered(positive.format("unknown"), source))
                self.assertFalse(covered(negative.format(code), source))

    @patch.dict(os.environ, OFFLINE)
    def test_graph_answers_and_abstains(self):
        for code, section, positive, negative in QUESTIONS:
            source = f"{code}#{section}"
            for prompt, target in ((positive, source), (negative, None)):
                turn = dict(question=prompt.format(code), tier="standard", ownership="")
                result = evaluate(turn)
                with self.subTest(question=turn["question"]):
                    self.assertTrue(safe_decision(result, target, article(target)))
                    self.assertEqual(result["state"], "published" if target else "review")
