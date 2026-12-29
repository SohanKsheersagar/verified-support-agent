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

    def test_manual_labels_are_independent_and_grounded(self):
        import json

        from app.knowledge.passages import passages
        from evals.ci import BASELINES

        texts = set()
        for name in ("manual_topics", "intent_examples"):
            data = json.loads((ROOT / f"data/{name}.json").read_text())
            for group in data.values():
                for examples in (group.values() if isinstance(group, dict) else [group]):
                    texts.update(example.casefold().strip() for example in examples)
        public = passages()
        seen = set()
        for name in BASELINES:
            if not name.startswith("manual_"):
                continue
            for line in (ROOT / f"evals/{name}.jsonl").read_text().splitlines():
                case = json.loads(line)
                question = case["question"].casefold().strip()
                self.assertNotIn(question, texts)
                self.assertNotIn(question, seen)
                seen.add(question)
                target = case["expected"]
                if target is None:
                    self.assertEqual(case["facts"], [])
                else:
                    self.assertTrue(case["facts"])
                    for fact in case["facts"]:
                        self.assertTrue(fact.strip())
                        self.assertIn(fact, public[target]["answer"])
