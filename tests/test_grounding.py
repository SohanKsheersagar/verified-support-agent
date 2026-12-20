import json
import unittest
from unittest.mock import patch

from app.agent.grounding import assess, quantities


class GroundingTests(unittest.TestCase):
    def test_quantities(self):
        self.assertEqual(quantities("PK-101 weighs 320 g."), {"pk-101", "320g"})
        self.assertNotEqual(quantities("$7.95"), quantities("$7.59"))
        self.assertNotEqual(quantities("30 days"), quantities("30 hours"))

    @patch("app.agent.grounding.model")
    def test_shadow_disagreement(self, model):
        encoder = model.return_value
        encoder.tokenizer.return_value = {"input_ids": [[1], [2]]}
        encoder.max_seq_length = 512
        encoder.predict.return_value = [[0.01, 0.98, 0.01]] * 2
        result = assess("The fee is $7.95.", "It costs $7.95. The fee is $7.59.")
        self.assertFalse(result["supported"])
        self.assertEqual([c["numbers_ok"] for c in result["claims"]], [True, False])
        self.assertEqual(result["claims"][0]["label"], "entailment")
        json.dumps(result, allow_nan=False)

    @patch("app.agent.grounding.model")
    def test_skip_unbounded_inputs(self, model):
        self.assertFalse(assess("A", "Item. " * 9)["supported"])
        self.assertFalse(assess("A", "")["supported"])
        model.assert_not_called()
        model.return_value.max_seq_length = 2
        model.return_value.tokenizer.return_value = {"input_ids": [[1, 2, 3]]}
        self.assertEqual(assess("A", "B")["status"], "truncation")
        model.return_value.predict.assert_not_called()
