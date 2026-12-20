import json
import unittest
from unittest.mock import patch

from app.knowledge import passages
from app.knowledge.hybrid import article, search
from app.knowledge.ranking import BM25, fuse, identify


class RetrievalTests(unittest.TestCase):
    def test_approval_and_visibility(self):
        self.assertEqual(len(passages.passages()), 758)
        self.assertIsNone(article("STAFF-QA#inspection"))
        self.assertIsNone(article("OLD-PK#compatibility"))
        original = article("PK-101#care")
        self.assertIn("PK-101", original["answer"])
        with patch.object(passages, "SOURCE") as source:
            source.read_bytes.return_value = b"changed"
            self.assertIsNone(article("PK-101#care"))
            self.assertFalse(search("How do I clean PK-101?")["hits"])

    def test_rank_fusion_and_product_identity(self):
        lexical = BM25(["Short PK-111 pack", "larger PK-112 pack"])
        self.assertEqual(lexical.score("pk-111").most_common(1)[0][0], 0)
        self.assertEqual(fuse([1, 2], [3, 2]).most_common(1)[0][0], 2)
        names = {"TN-101": "Haven tent Alder 1"}
        self.assertEqual(identify("Haven tent Alder 10", names)[0], set())
        self.assertEqual(identify("Which cover fits Haven tent Alder 1?", names)[0], {"TN-101"})

    def test_real_offline_retrieval(self):
        result = search("Which cover fits PK-101 in a downpour?")
        json.dumps(result, allow_nan=False)
        self.assertTrue(result["accepted"])
        first = result["hits"][0]
        self.assertEqual(first["id"], "PK-101#compatibility")
        self.assertEqual(article(first["id"])["version"], first["version"])
        for stage in ["dense", "lexical", "fused"]:
            self.assertTrue(result[stage])
            self.assertTrue(set(result[stage]) <= passages.passages().keys())
        for query in [
            "Which cover fits PK-101 and PK-102?",
            "Which cover fits PK-999?",
            "Who won the baseball game?",
            "What is the factory defect grading code for an uneven seam?",
        ]:
            self.assertFalse(search(query)["accepted"], query)
