"""Run the local language model on manual paraphrases and unsupported controls."""

import argparse
import json
import os
from collections import Counter
from unittest.mock import patch

from app.agent.engine import evaluate
from app.knowledge.hybrid import search
from app.knowledge.passages import article
from app.llm.local import server
from app.settings import ROOT
from evals.benchmark import latency
from evals.ci import BASELINES, OFFLINE

SETS = {name: baseline[:2] for name, baseline in BASELINES.items()}


# Independent checks on the exact requested fact when the source permits a shorter reply.
REQUIRED = {
    "PK-101#compatibility": ["1 L reservoir"],
    "PK-104#compatibility": ["Cloud C24"],
    "PK-119#compatibility": ["Cloud C24"],
    "DF-114#specs": ["65 cm"],
    "TN-114#specs": ["272 by 220 cm"],
}


def grounded(result, target, facts):
    item = article(target) if target else None
    if not item or result["source"] != target:
        return False
    reply = result["reply"]
    trace = result["trace"]
    return (
        trace.get("verified") is True
        and trace.get("covered") is True
        and trace.get("version") == item["version"]
        and trace["evidence"]["answer"] == item["answer"]
        and (reply == item["answer"] or exact_excerpt(reply, item["answer"]))
        and all(fact in reply for fact in facts)
    )


def exact_excerpt(reply, passage):
    parts = passage.split(". ")
    return len(parts) == 3 and reply in [parts[0] + ". " + parts[1] + ".", parts[0] + ". " + parts[2]]


def run(name):
    counts = Counter()
    elapsed = []
    rows = (ROOT / "evals" / (name + ".jsonl")).read_text().splitlines()
    for number, line in enumerate(rows, 1):
        row = json.loads(line)
        if row.get("split", "test") != "test":
            continue
        question, target = row["question"], row["expected"]
        hits = search(question)["hits"]
        if target:
            counts["answerable"] += 1
            counts["first"] += hits[0]["id"] == target
            counts["top5"] += any(h["id"] == target for h in hits)
        else:
            counts["negative"] += 1
        result = evaluate(dict(question=question, tier="standard", ownership=""))
        trace = result["trace"]
        status = trace.get("answerability", {}).get("status")
        if status == "unavailable":
            raise RuntimeError("Manual inference unavailable")
        if status == "local":
            elapsed.append(trace["elapsed_ms"])
        if result["state"] == "published":
            if grounded(result, target, row.get("facts", REQUIRED.get(target, []))):
                counts["correct"] += 1
            else:
                counts["wrong"] += 1
                print(name, number, "WRONG", target, result["source"], result["reply"])
        elif target:
            print(name, number, "held", result["reason"], status)
        elif result["reply"] or result["source"]:
            counts["wrong"] += 1
    if (counts["answerable"], counts["negative"]) != SETS[name]:
        raise ValueError("Manual labels changed")
    print(
        name,
        dict(counts),
        "local calls",
        len(elapsed),
        "p50/p95 ms",
        latency(elapsed) if elapsed else "-",
    )
    return counts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=SETS)
    selected = parser.parse_args().split
    with patch.dict(os.environ, OFFLINE, MANUAL_REASONER="local"):
        server.request(None)
        scores = {name: run(name) for name in SETS if not selected or selected == name}
    from evals.journeys import score

    failures = score("manual_dialogue") if not selected else 0
    return failures | int(
        any(
            s["wrong"] or s["correct"] / s["answerable"] < (0.9 if name == "retrieval" else 0.8)
            for name, s in scores.items()
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
