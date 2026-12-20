from argparse import Namespace
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
from unittest.mock import patch

from evals import reviewed
from app.knowledge.passages import article


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.rows = reviewed.load()
        self.cover = next(row for row in self.rows if row.id == "pk101-cover")

    def test_validation(self):
        with self.assertRaises(ValueError):
            reviewed.validate([self.cover, self.cover])
        with self.assertRaises(ValueError):
            reviewed.validate([self.cover.model_copy(update={"version": "0" * 64})])
        with self.assertRaises(ValueError):
            reviewed.Review.model_validate(self.cover.model_dump(exclude={"reviewer"}))

    def test_verified_send(self):
        row = self.cover
        result = dict(
            state="published",
            source=row.source,
            reply=article(row.source)["answer"],
            trace=dict(verified=True, version=row.version),
        )
        self.assertTrue(reviewed.matches(row, result))
        self.assertFalse(reviewed.matches(row, result | dict(reply="A different answer")))
        self.assertFalse(reviewed.matches(row, result | dict(trace={})))
        self.assertFalse(reviewed.matches(row, result | dict(source="PK-101#care")))

    def test_no_implicit_decision(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "cases.jsonl"
            original = self.cover.model_dump_json() + "\n"
            path.write_text(original)
            args = Namespace(
                id="example",
                reviewer="tester",
                question="How should I dry this pack?",
                source="PK-101#care",
            )
            with patch.object(reviewed, "LABELS", path), patch("builtins.print"):
                with patch("builtins.input", side_effect=["", "No decision yet"]), self.assertRaises(
                    ValueError
                ):
                    reviewed.add(args)
                self.assertEqual(path.read_text(), original)
                with patch("builtins.input", side_effect=["review", "Need a clear product reference"]):
                    reviewed.add(args)
                row = reviewed.load()[-1]
                self.assertEqual(row.origin, "interactive")
                self.assertEqual(row.decision, "review")
                self.assertFalse(reviewed.matches(row, dict(state="review", reply="Leaked", source="")))
