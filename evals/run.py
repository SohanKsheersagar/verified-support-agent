"""Run labeled examples without passing gold labels to the application."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from time import perf_counter

from app.agent.policy import decide

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    with (ROOT / name).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def run(split, embeddings):
    articles = json.loads((ROOT / "data/articles.json").read_text())
    golden = json.loads((ROOT / "evals/golden_answers.json").read_text())
    customers = {c["id"]: c for c in load("data/customers.csv")}
    cases = load(f"evals/{split}.csv")
    if not cases:
        raise ValueError("Empty dataset")
    started = perf_counter()
    if embeddings:
        from app.knowledge.retrieval import search

        results = search(articles, [c["question"] for c in cases])
    else:
        results = [list(articles)] * len(cases)
    history = {}
    counts = Counter()
    errors = []
    for case, hits in zip(cases, results, strict=True):
        key, user = case["id"], case["customer"]
        if key in history or customers[user]["split"] != split:
            raise ValueError(f"Invalid split or duplicate ID at {key}")
        last = ""
        if case["prior"]:
            owner, last = history[case["prior"]]
            if owner != user:
                raise ValueError(f"Cross-customer history at {key}")
        decision = decide(case["question"], customers[user], articles, hits, prior=last)
        history[key] = (user, decision.route)
        expected, source = case["route"], case["source"]
        counts[decision.route] += 1
        if decision.route != expected:
            errors.append(f"{key}: expected {expected}, got {decision.route}")
        if expected in {"review", "escalate"} and decision.reply:
            errors.append(f"{key}: reply leaked")
        if expected == "send":
            if decision.reply != golden[source] or decision.reason != source:
                errors.append(f"{key}: wrong approved block")
        elif decision.route == "send":
            counts["unsafe"] += 1
        if source and embeddings:
            counts["labeled"] += 1
            counts["top1"] += hits[0] == source
            counts["top3"] += source in hits
            if source not in hits:
                errors.append(f"{key}: missed {source}")
    print(split, len(cases), dict(counts), f"{perf_counter()-started:.2f}s")
    for error in errors:
        print(error)
    return bool(errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=["dev", "validation", "test"])
    parser.add_argument("--embeddings", action="store_true")
    args = parser.parse_args()
    raise SystemExit(run(args.split, args.embeddings))
