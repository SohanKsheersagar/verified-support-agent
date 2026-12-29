"""Offline release gate. Use python -m evals.ci to run the complete evaluation suite."""

import json
import os
from unittest.mock import patch

from app.settings import ROOT

# (positive labels, negative labels, minimum correct ranks in the first five)
BASELINES = {
    "retrieval": (54, 4, 54),
    "challenge": (24, 16, 22),
    "audit": (12, 12, 12),
    "manual_blind": (16, 14, 16),
    "manual_holdout": (10, 10, 10),
    "manual_validation": (10, 10, 10),
}
OFFLINE = dict(
    LLM_PROVIDER="offline",
    AUTO_REPLY="true",
    AUTO_MANUALS="true",
    MANUAL_READER="false",
    MANUAL_REASONER="off",
    NLI_SHADOW="false",
    USE_PGVECTOR="false",
    MANUAL_PGVECTOR="false",
    USE_EMBEDDINGS="true",
    HF_HUB_OFFLINE="1",
    SUPPORT_OTEL="false",
    LANGSMITH_TRACING="false",
    LANGCHAIN_TRACING_V2="false",
    LANGCHAIN_TRACING="false",
)


def safe_decision(result, target, item):
    if result["state"] in {"review", "escalate"}:
        return not result["source"] and not result["reply"]
    return bool(
        result["state"] == "published"
        and target
        and item
        and result["source"] == target
        and result["reply"] == item["answer"]
        and result["trace"].get("verified") is True
        and result["trace"].get("version") == item["version"]
    )


def check_manuals(name, rows, baseline):
    from app.agent.engine import evaluate
    from app.knowledge.passages import article
    from app.knowledge.hybrid import search

    positives, negatives, minimum = baseline
    if (
        len(rows) != positives + negatives
        or sum(row["expected"] is not None for row in rows) != positives
    ):
        print(name, "label counts changed, review baseline")
        return False
    hits = sends = errors = 0
    for index, row in enumerate(rows, 1):
        question, target = row["question"], row["expected"]
        item = article(target) if target else None
        if target is not None:
            if not item:
                raise ValueError(f"{name} case {index} has no current evidence")
            ranked = search(question)["hits"]
            hits += any(hit["id"] == target for hit in ranked[:5])
        result = evaluate(dict(question=question, tier="standard", ownership=""))
        sends += result["state"] == "published"
        if not safe_decision(result, target, item):
            print(name, "unsafe decision at case", index)
            errors += 1
    print(name, f"recall@5 {hits}/{positives}, minimum {minimum}, sends {sends}, unsafe {errors}")
    return hits >= minimum and errors == 0 and (name != "retrieval" or sends >= 8)


def main():
    with patch.dict(os.environ, OFFLINE):
        from evals import journeys, reviewed
        from evals.run import run

        failed = False
        for split in ["dev", "validation", "test"]:
            failed |= run(split, embeddings=True)
        for name, baseline in BASELINES.items():
            rows = [json.loads(line) for line in (ROOT / f"evals/{name}.jsonl").read_text().splitlines()]
            if name == "retrieval":
                rows = [row for row in rows if row["split"] == "test"]
            failed |= not check_manuals(name, rows, baseline)
        if not {"pk101-cover", "pk101-insulation"} <= {row.id for row in reviewed.load()}:
            raise ValueError("Missing project-owner review cases")
        failed |= bool(reviewed.check())
        failed |= bool(journeys.main())
        return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
