"""Shadow comparison of MiniLM and feature rankings over the same retrieved sections."""

import json
from statistics import mean
from time import perf_counter

import numpy as np
from sentence_transformers import CrossEncoder
from torch.nn import Identity

from app.knowledge.hybrid import search
from app.knowledge.passages import passages
from app.settings import ROOT
from evals.benchmark import latency, rank5

MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"


def rerank(model, question, pool, items):
    ids = sorted(pool)
    pairs = [(question, items[key]["title"] + "\n" + items[key]["answer"]) for key in ids]
    logits = model.predict(pairs, activation_fn=Identity(), show_progress_bar=False)
    if np.shape(logits) != (len(ids),) or not np.isfinite(logits).all():
        raise ValueError("Expected a finite score per candidate")
    return [ids[i] for i in np.argsort(-logits, kind="stable")]


def compare(model, items, dataset):
    ranks = {"Feature": [], "MiniLM": []}
    search_ms, neural_ms, sizes = [], [], []
    recovered = 0
    for line in (ROOT / f"evals/{dataset}.jsonl").read_text().splitlines():
        row = json.loads(line)
        question, target = row["question"], row["expected"]
        if not target or row.get("split", "test") != "test":
            continue
        if target not in items:
            raise ValueError(f"Unapproved target {target}")
        start = perf_counter()
        result = search(question, include_pool=True)
        middle = perf_counter()
        pool = result["pool"]
        if pool[:5] != [h["id"] for h in result["hits"]] or len(set(pool)) != len(pool):
            raise ValueError("Candidate pool inconsistent with retrieval")
        neural = rerank(model, question, pool, items)
        neural_ms.append(1000 * (perf_counter() - middle))
        search_ms.append(1000 * (middle - start))
        recovered += target in pool
        sizes.append(len(pool))
        ranks["Feature"].append(rank5(pool, target))
        ranks["MiniLM"].append(rank5(neural, target))

    total = len(sizes)
    print(f"{dataset}: candidates {min(sizes)}–{max(sizes)}, target present {recovered}/{total}")
    for method, values in ranks.items():
        recall = sum(bool(rank) for rank in values)
        mrr = mean(1 / rank if rank else 0 for rank in values)
        print(f"| {dataset} | {method} | {values.count(1)}/{total} | {recall}/{total} | {mrr:.3f} |")
    print(f"Baseline search {latency(search_ms)} ms. Additional MiniLM {latency(neural_ms)} ms.")


def run():
    items = passages()
    if not items:
        raise ValueError("Missing approved corpus")
    model = CrossEncoder(MODEL, revision=REVISION, device="cpu", local_files_only=True)
    query = "Which cover fits PK-101 in a downpour?"
    rerank(model, query, search(query, include_pool=True)["pool"], items)
    for dataset in ("retrieval", "challenge"):
        compare(model, items, dataset)


if __name__ == "__main__":
    run()
