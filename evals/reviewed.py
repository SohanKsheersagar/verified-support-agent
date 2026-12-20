"""Collect explicit human decisions on synthetic questions and replay them offline."""

import argparse
from datetime import date
import os
from typing import Literal
from unittest.mock import patch

from pydantic import Field

from app.contracts import Contract, Text
from app.knowledge.passages import article
from app.privacy import SECRET
from app.settings import ROOT

LABELS = ROOT / "evals/reviewed.jsonl"


class Review(Contract):
    id: str = Field(pattern=r"^[a-z0-9-]{1,64}$")
    question: Text = Field(max_length=400)
    source: Text = Field(max_length=80)
    version: str = Field(pattern=r"^[a-f0-9]{64}$")
    decision: Literal["send", "review"]
    reviewer: str = Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_-]{1,48}$")
    reviewed_on: date
    reason: Text = Field(min_length=5, max_length=300)
    origin: Literal["project-interview", "interactive"]


def validate(rows):
    if not rows:
        raise ValueError("Missing review cases")
    seen = set()
    for row in rows:
        if row.id in seen:
            raise ValueError(f"Duplicate review ID {row.id}")
        seen.add(row.id)
        if row.reviewed_on > date.today() or SECRET.search(row.question + " " + row.reason):
            raise ValueError(f"Check review date and remove sensitive details for {row.id}")
        item = article(row.source)
        if not item or item["version"] != row.version:
            raise ValueError(f"Re-review unavailable or changed evidence for {row.id}")


def load():
    rows = [Review.model_validate_json(line) for line in LABELS.read_text().splitlines()]
    validate(rows)
    return rows


def add(args):
    item = article(args.source)
    if not item:
        raise ValueError("Select a current public passage")
    print(args.question, args.source, item["answer"], sep="\n")
    decision = input("Type send or review after reading both question and evidence > ").strip()
    reason = input("Explain the decision > ").strip()
    row = Review(
        id=args.id,
        question=args.question,
        source=args.source,
        version=item["version"],
        reviewer=args.reviewer,
        reviewed_on=date.today(),
        decision=decision,
        reason=reason,
        origin="interactive",
    )
    validate([*load(), row])
    with LABELS.open("a", encoding="utf-8") as output:
        output.write(row.model_dump_json() + "\n")


def matches(row, result):
    if row.decision == "review":
        return result["state"] == "review" and not result["reply"] and not result["source"]
    item = article(row.source)
    trace = result["trace"]
    return bool(
        item
        and result["state"] == "published"
        and result["source"] == row.source
        and trace.get("verified") is True
        and trace.get("version") == row.version == item["version"]
        and result["reply"] == item["answer"]
    )


def check():
    rows = load()
    passed = 0
    with patch.dict(
        os.environ,
        LLM_PROVIDER="offline",
        AUTO_REPLY="true",
        AUTO_MANUALS="true",
        MANUAL_READER="false",
        HF_HUB_OFFLINE="1",
        USE_PGVECTOR="false",
        MANUAL_PGVECTOR="false",
        NLI_SHADOW="false",
        SUPPORT_OTEL="false",
        LANGSMITH_TRACING="false",
        LANGCHAIN_TRACING_V2="false",
    ):
        from app.agent.engine import evaluate

        for row in rows:
            result = evaluate(dict(question=row.question, tier="standard", ownership=""))
            ok = matches(row, result)
            passed += ok
            print(row.id, "PASS" if ok else "FAIL", row.decision, result["state"], result["reason"])
    return int(passed != len(rows))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    sub.add_parser("check")
    review = sub.add_parser("add", help="Review one synthetic question locally")
    for field in ["id", "reviewer", "source", "question"]:
        review.add_argument("--" + field, required=True)
    args = cli.parse_args()
    if args.command == "check":
        return check()
    add(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
