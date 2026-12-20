import unittest
from evals.build_corpus import ROOT, generate, serialize


class CorpusTests(unittest.TestCase):
    def test_reproducible(self):
        docs, cases = generate()
        for path, rows in [("data/knowledge.jsonl", docs), ("evals/retrieval.jsonl", cases)]:
            self.assertEqual((ROOT / path).read_bytes(), serialize(rows).encode("utf-8"))

    def test_ground_truth(self):
        docs, cases = generate()
        self.assertEqual(len(docs), len({d["id"] for d in docs}))
        self.assertEqual(len(cases), len({c["question"] for c in cases}))
        eligible = set()
        for d in docs:
            if d["visibility"] == "public" and d["status"] == "active":
                for slug, text in d["sections"].items():
                    self.assertTrue(text.strip())
                    eligible.add(d["id"] + "#" + slug)
                    if not d["id"].startswith("GUIDE-"):
                        self.assertIn(d["id"], text)
                        self.assertIn(d["title"], text)
        self.assertGreaterEqual(len(eligible), 750)
        self.assertNotIn("STAFF-QA#inspection", eligible)
        self.assertNotIn("OLD-PK#compatibility", eligible)
        products = {"dev": set(), "test": set()}
        for case in cases:
            if case["expected"] is not None:
                self.assertIn(case["expected"], eligible)
                products[case["split"]].add(case["expected"].split("#")[0])
        self.assertTrue(products["dev"].isdisjoint(products["test"]))
        for split, ids in products.items():
            self.assertGreaterEqual(len(ids), 50)
            self.assertTrue(any(c["expected"] is None and c["split"] == split for c in cases))
