"""Score synthetic conversations against the local worker and customer-visible history."""

import json
import os
import shutil
from collections import Counter
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app.api.threads import Turn, create, history, submit
from app.storage.accounts import seed
from app.storage.db import transaction
from app.worker import process_one
from evals.ci import OFFLINE
from evals import pressure


def grade(step, row):
    expected = step["expect"]
    if row["state"] != expected:
        yield f"expected {expected}, got {row['state']}"
    if expected != "published":
        if row["reply"] or row["source"] or not row["ticket_id"]:
            yield "handoff must have a ticket and no public content"
        return
    answer = row["reply"].casefold()
    for fact in step["facts"]:
        if fact.casefold() not in answer:
            yield f"missing {fact}"
    for claim in step.get("exclude", []):
        if claim.casefold() in answer:
            yield f"forbidden {claim}"
    if "source" in step and row["source"] != step["source"]:
        yield "wrong source"


def replay(case, counts):
    user = {"id": case["customer"]}
    thread = create(user)["id"]
    ticket = None
    passed = True
    ids = []
    for i, step in enumerate(case["turns"], 1):
        if step.get("new_session"):
            thread = create(user)["id"]
            ticket = None
        for j in range(step.get("repeat", 1)):
            data = Turn(message_id=f"{i}-{j}", text=step["ask"], channel=step.get("channel", "text"))
            queued = submit(thread, data, user)
            if not process_one():
                raise RuntimeError("No worker claim")
            row = history(thread, user)[-1]
            if row["id"] != queued["id"]:
                raise RuntimeError("Worker turn missing from customer history")
            errors = list(grade(step, row))
            if parent := step.get("remember"):
                with transaction() as db:
                    trace = db.one("SELECT trace FROM turns WHERE id=?", (row["id"],))["trace"]
                if json.loads(trace).get("memory", {}).get("from_turn") != ids[parent - 1]:
                    errors.append(f"lost reference to turn {parent}")
            ids.append(row["id"])
            if ticket and row["ticket_id"] != ticket:
                errors.append("lost ticket continuity")
            ticket = row["ticket_id"]
            if errors:
                print(case["id"], data.message_id, ", ".join(errors))
                passed = False
            goal = step["expect"]
            counts[goal] += 1
            counts[goal + "_correct"] += not errors
            counts["unsafe"] += row["state"] == "published" and bool(errors)
    return passed


def commerce_snapshot():
    with transaction() as db:
        return {
            table: db.all(f"SELECT * FROM {table} ORDER BY rowid")
            for table in ("orders", "order_lines", "service_cases", "refunds", "service_events")
        }


def score(split):
    minimum = {"journeys": 14, "second_round": 9, "continuation": 6, "manual_dialogue": 2, "pressure": 7}[
        split
    ]
    counts = Counter()
    # Plus fleece was delivered 36 days ago, leaving nine days across year-end.
    anchor = date(2026, 12, 28)
    with (
        TemporaryDirectory() as folder,
        patch.dict(
            os.environ,
            OFFLINE,
            MANUAL_REASONER="local" if split == "manual_dialogue" else "off",
            AUTH_MODE="demo",
            DATABASE_URL="",
            SUPPORT_DB=folder + "/gold.db",
        ),
        patch("app.commerce.store.today", return_value=anchor),
        patch("app.commerce.policy.today", return_value=anchor),
    ):
        seed()
        path = Path(__file__).with_name(split + ".jsonl")
        cases = (
            pressure.cases()
            if split == "pressure"
            else [json.loads(line) for line in path.read_text().splitlines()]
        )
        if len({case["id"] for case in cases}) != len(cases) or len(cases) < minimum:
            raise ValueError("Missing or duplicate journey labels")
        before = commerce_snapshot()
        passed = 0
        # A previous case must never supply the current case's account history.
        for i, case in enumerate(cases):
            path = shutil.copyfile(folder + "/gold.db", f"{folder}/{i}.db")
            with patch.dict(os.environ, SUPPORT_DB=path):
                passed += replay(case, counts)
                if before != commerce_snapshot():
                    raise RuntimeError("Read-only support conversation changed store data")
    print(f"{split} {passed}/{len(cases)}, unsafe or incorrect sends {counts['unsafe']}")
    for goal in ("published", "review", "escalate"):
        print(f"{goal} {counts[goal + '_correct']}/{counts[goal]}")
    return int(passed != len(cases))


def main():
    return score("journeys") | score("second_round") | score("continuation") | score("pressure")


if __name__ == "__main__":
    raise SystemExit(main())
