import unittest
from unittest.mock import patch

from evals.ci import check_manuals, safe_decision


class GateTests(unittest.TestCase):
    def test_publish_requires_complete_current_evidence(self):
        item = dict(answer="Example", version="v1")
        result = dict(
            state="published", source="item", reply="Example", trace=dict(verified=True, version="v1")
        )
        self.assertTrue(safe_decision(result, "item", item))
        self.assertFalse(safe_decision(result, None, None))
        for change in [
            dict(source="other"),
            dict(reply="Altered"),
            dict(trace=dict(verified=True, version="v0")),
            dict(state="review"),
        ]:
            self.assertFalse(safe_decision(result | change, "item", item))

    @patch("builtins.print")
    @patch("app.agent.engine.evaluate")
    @patch("app.knowledge.hybrid.search")
    def test_regression_despite_safe_hold(self, search, evaluate, log):
        target = "PK-101#care"
        rows = [dict(question="Question", expected=target)]
        evaluate.return_value = dict(state="review", reply="", source="")
        search.return_value = dict(hits=[dict(id="other")] * 5 + [dict(id=target)])
        self.assertFalse(check_manuals("example", rows, (1, 0, 1)))
        search.return_value["hits"].pop(0)
        self.assertTrue(check_manuals("example", rows, (1, 0, 1)))
        self.assertFalse(check_manuals("example", [], (1, 0, 1)))
        evaluate.assert_called_with(dict(question="Question", tier="standard", ownership=""))
