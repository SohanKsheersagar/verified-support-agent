"""Architecture checks for the semantic router. Run with the normal unit tests."""

import ast
import unittest

from app.settings import ROOT


def violations(source):
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = ast.unparse(node.func)
            if name.startswith("re.") and node.args:
                pattern = node.args[0]
                # Permit structural delimiters and numeric references, never topic words.
                if not isinstance(pattern, ast.Constant) or any(
                    word.isalpha() and len(word) > 1 and word not in {"and", "but"}
                    for word in "".join(
                        c if c.isascii() and c.isalpha() else " " for c in str(pattern.value)
                    ).split()
                ):
                    yield node.lineno
            if name.endswith((".startswith", ".endswith", ".find", ".count", ".index")):
                yield node.lineno
        if isinstance(node, ast.Compare):
            for op, rhs in zip(node.ops, node.comparators):
                if isinstance(op, (ast.In, ast.NotIn)) and isinstance(rhs, (ast.Name, ast.Call)):
                    if any(
                        isinstance(n, ast.Name) and n.id in {"text", "question", "message", "q"}
                        for n in ast.walk(rhs)
                    ):
                        if not isinstance(node.left, ast.Constant) or str(node.left.value).isalnum():
                            yield node.lineno
                if isinstance(node.left, ast.Name) and node.left.id in {
                    "text",
                    "question",
                    "message",
                    "q",
                }:
                    if isinstance(rhs, (ast.Constant, ast.List, ast.Tuple, ast.Set)):
                        yield node.lineno


class RoutingRules(unittest.TestCase):
    def test_classifier_and_policy_have_no_topic_matching(self):
        for module in ("intent", "policy", "planner"):
            source = (ROOT / "app/agent" / f"{module}.py").read_text()
            self.assertEqual(list(violations(source)), [], module)

    def test_linter_catches_shortcuts(self):
        for expression in (
            '"refund" in text.casefold()',
            'text.startswith("return")',
            "any(word in question for word in keywords)",
            're.search(r"refund|charge", q)',
            'text == "help"',
            'message in ("hello", "hi")',
        ):
            self.assertTrue(list(violations(expression)), expression)
