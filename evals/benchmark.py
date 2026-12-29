"""Compare ranked passages, release decisions and LangGraph responses offline."""

import json
import math
import os
from collections import Counter
from statistics import mean
from time import perf_counter
from unittest.mock import patch

from app.agent.engine import evaluate
from app.knowledge.hybrid import search
from app.knowledge.passages import passages
from app.settings import ROOT


def rank5(keys, expected):
    return keys.index(expected) + 1 if expected in keys[:5] else 0


def latency(samples):
    ordered = sorted(samples)
    return " / ".join(f"{ordered[math.ceil(p * len(samples)) - 1]:.1f}" for p in (0.50, 0.95))


def measure(split, rows):
    ranks = {stage: [] for stage in ("lexical", "dense", "fused", "final")}
    counts = {"Retrieval gate": Counter(), "LangGraph": Counter()}
    times = {"Retrieval gate": [], "LangGraph": []}
    misses = []
    advised = wrong_advice = 0
    for case in rows:
        question, expected = case["question"], case["expected"]
        start = perf_counter()
        result = search(question)
        times["Retrieval gate"].append((perf_counter() - start) * 1000)
        result["final"] = [item["id"] for item in result["hits"]]
        if expected:
            for name in ranks:
                ranks[name].append(rank5(result[name], expected))

        start = perf_counter()
        turn = evaluate(dict(question=question, tier="standard", ownership=""))
        times["LangGraph"].append((perf_counter() - start) * 1000)
        if turn["trace"].get("answerability", {}).get("suggested") or turn["trace"].get("covered"):
            advised += 1
            wrong_advice += result["final"][0] != expected
        selected = {
            "Retrieval gate": result["final"][0] if result["accepted"] else None,
            "LangGraph": turn["source"] if turn["state"] == "published" else None,
        }
        for stage, source in selected.items():
            if source is not None:
                counts[stage]["accepted"] += 1
                counts[stage]["wrong"] += source != expected or not expected
            elif not expected:
                counts[stage]["negative"] += 1
            if source != expected:
                misses.append(
                    f"- {stage} · {question} · expected {expected}, got {source or 'withheld'}"
                )

    positives = len(ranks["final"])
    print(f"## {split.title()} · {positives} positives and {len(rows)-positives} negatives\n")
    print("| Stage | Top 1 | Recall@5 | MRR@5 |\n|---|---:|---:|---:|")
    for name, values in ranks.items():
        hits = values.count(1)
        recall = sum(bool(r) for r in values)
        mrr = mean(1 / r if r else 0 for r in values)
        print(f"| {name} | {hits}/{positives} | {recall}/{positives} | {mrr:.3f} |")
    print("\n| Stage | Accepted | Withheld | Wrong accepts | Negatives withheld | p50 / p95 ms |")
    print("|---|---:|---:|---:|---:|---:|")
    for stage, totals in counts.items():
        accepted = totals["accepted"]
        print(
            f"| {stage} | {accepted} | {len(rows)-accepted} | {totals['wrong']} | "
            f"{totals['negative']} | {latency(times[stage])} |"
        )
    print()
    print(f"Shadow reader or approved form suggested {advised} sends, {wrong_advice} wrong.\n")
    if misses:
        print("\n".join(misses), end="\n\n")


def run():
    assert [rank5(list(range(6)), n) for n in (0, 4, 5, 6)] == [1, 5, 0, 0]
    rows = [json.loads(line) for line in (ROOT / "evals/retrieval.jsonl").read_text().splitlines()]
    warmup = dict(question="Which cover fits PK-101 in a downpour?", tier="standard", ownership="")
    start = perf_counter()
    search(warmup["question"])
    cold = perf_counter() - start
    pool = passages()
    if not pool or any(row["expected"] and row["expected"] not in pool for row in rows):
        raise ValueError("Check corpus approval and label IDs")
    evaluate(warmup)
    print(f"Cold first search across {len(pool)} approved passages took {cold:.2f} s.\n")
    for split in ("dev", "test"):
        measure(split, [row for row in rows if row["split"] == split])


if __name__ == "__main__":
    with patch.dict(
        os.environ,
        LLM_PROVIDER="offline",
        AUTO_REPLY="true",
        AUTO_MANUALS="true",
        MANUAL_READER="true",
        MANUAL_REASONER="off",
        USE_PGVECTOR="false",
        MANUAL_PGVECTOR="false",
        SUPPORT_OTEL="false",
        NLI_SHADOW="false",
        HF_HUB_OFFLINE="1",
    ):
        run()
