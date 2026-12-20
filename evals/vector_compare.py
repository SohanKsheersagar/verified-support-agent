"""Compare complete local and PostgreSQL searches on the same ordered questions."""

import json
import os
from time import perf_counter
from unittest.mock import patch
from app.settings import ROOT
from app.knowledge.hybrid import search
from evals.benchmark import latency


def run():
    cases = [
        json.loads(line)
        for file in ("retrieval", "challenge")
        for line in (ROOT / f"evals/{file}.jsonl").read_text().splitlines()
    ]
    results = []
    for active in ("false", "true"):
        with patch.dict(os.environ, MANUAL_PGVECTOR=active):
            start = perf_counter()
            search(cases[0]["question"])
            print("pgvector", active, "first ms", round((perf_counter() - start) * 1000))
            decisions = []
            durations = []
            for row in cases:
                start = perf_counter()
                result = search(row["question"])
                durations.append((perf_counter() - start) * 1000)
                decisions.append((result["hits"][0]["id"], result["accepted"]))
            print("queries", len(cases), "p50 / p95 ms", latency(durations))
            results.append(decisions)
    changes = sum(a != b for a, b in zip(*results, strict=True))
    print("Top match or gate differences", changes)
    if changes:
        raise SystemExit(1)


if __name__ == "__main__":
    run()
