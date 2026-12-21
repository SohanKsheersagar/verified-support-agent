"""Collect delivery reports without turning a customer's claim into a store fact."""

import json
import os
from typing import Literal

from pydantic import Field

from app.agent.incidents import parse
from app.commerce import policy, store
from app.commerce.lookup import references, question_only, render
from app.contracts import Contract, Text
from app.knowledge.catalog import version
from app.storage.db import transaction


class Report(Contract):
    order_id: str | None = None
    issues: dict[Literal["missing", "damaged"], Text | None] = Field(default_factory=dict)
    notes: list[Text] = Field(default_factory=list, max_length=6)
    findings: list[Text] = Field(default_factory=list)
    records: list[Text] = Field(default_factory=list)
    pending: Literal["order", "missing", "damaged", "detail", ""] = ""
    snapshot: str = ""
    parent: str | None = None


def context(db, turn):
    # A short interruption (FAQ, tracking) may sit between a question and its answer.
    history = db.all(
        """SELECT t.id,t.trace,t.state,t.reviewer FROM turns t JOIN threads h ON h.id=t.thread_id
           WHERE h.customer_id=? AND h.id=? AND t.created<? AND t.created>=?
           ORDER BY t.created DESC,t.id DESC LIMIT 8""",
        (turn["customer_id"], turn["thread_id"], turn["created"], turn["created"] - 48 * 3600),
    )
    for row in history:
        if row["state"] != "published" or row["reviewer"]:
            break
        trace = json.loads(row["trace"])
        if trace.get("verified") and trace.get("investigation"):
            report = Report.model_validate(trace["investigation"])
            report.parent = row["id"]
            return report
    return Report()


def prompt(report, rows):
    if report.pending == "order":
        return "Which order was this? You can find the TH number in My orders."
    names = ", ".join(r["item"] for r in rows if r["id"] in report.records)
    intro = f"I’m sorry about that. I found {names} on {report.order_id}. "
    if len(report.notes) > 1 and not references(report.notes[-1]):
        intro = "Thanks for clarifying. "
    if report.pending == "missing":
        return intro + "Which item was missing?"
    if report.pending == "damaged":
        return intro + "Which item arrived damaged?"
    missing = report.issues.get("missing")
    status = next(
        (render(r, "order_status") for r in rows if r["item"] == missing and r["id"] in report.records),
        "",
    )
    return (status + " " if status else "") + f"What went wrong with the {report.issues['damaged']}?"


def advance(report, question, rows):
    ids = references(question)
    order = ids[0] if len(ids) == 1 else report.order_id
    scoped = [r for r in rows if not order or r["order_id"] == order]
    issues, bare = parse(question_only(question), scoped or rows)
    if not report.issues and not issues:
        return None
    if len(report.notes) >= 5:
        return "clarification_limit"
    report.notes.append(question)
    if len(ids) > 1 or (report.order_id and order != report.order_id) or not scoped:
        return "order_conflict"
    if report.pending == "detail":
        if issues.get("damaged") and issues["damaged"] != report.issues["damaged"]:
            return "conflicting_items"
        # Free-form symptoms are recorded as claims only.
        report.pending = ""
        return "delivery_review"
    if bare and report.pending in ("missing", "damaged"):
        issues[report.pending] = bare
    for kind, name in issues.items():
        if name and report.issues.get(kind) not in (None, name):
            return "conflicting_items"
        if name or kind not in report.issues:
            report.issues[kind] = name
    selected = [i for i in report.issues.values() if i]
    if len(set(selected)) != len(selected):
        return "conflicting_items"
    keys = {r["order_id"] for r in scoped}
    if selected:
        for item in selected:
            keys &= {r["order_id"] for r in scoped if r["item"] == item}
    elif not order:
        delivered = {r["order_id"] for r in scoped if r["delivered"]}
        if len(delivered) == 1:
            keys = delivered
    if len(keys) != 1:
        report.pending = "order"
        return "clarify" if keys else "order_conflict"
    report.order_id = keys.pop()
    lines = [r for r in scoped if r["order_id"] == report.order_id]
    if len(lines) > 10 or len(set(r["item"] for r in lines)) != len(lines):
        return "ambiguous_lines"
    report.records = [r["id"] for r in lines]
    report.pending = next(
        (k for k in ("missing", "damaged") if k in report.issues and not report.issues[k]), ""
    )
    if not report.pending and "damaged" in report.issues:
        report.pending = "detail"
    return "clarify" if report.pending else "delivery_review"


def findings(report, rows):
    facts = []
    for row in rows:
        if row["id"] not in report.records:
            continue
        facts.append(f'{row["id"]} · {row["item"]}: {row["shipment"]}, {row["status"]}')
        for case in row["cases"]:
            facts.append(f'{case["id"]} · {case["kind"]}: {case["state"]}')
        if row["item"] == report.issues.get("damaged"):
            request = policy.RequestDetails(kind="return", quantity=1, reason="damaged")
            offer = policy.preview(row, request)
            facts.append(
                f'{row["id"]} · {offer.version} · hypothetical damaged return of one unit: '
                f"{offer.outcome}. {offer.explanation}"
            )
    return facts


def investigate(turn, trace):
    with transaction() as db:
        report = context(db, turn)
        rows = store.lines(db, turn["customer_id"])
    if not rows or (not question_only(turn["question"]) and not report.issues):
        return None
    prior = (report.pending, report.issues.copy())
    reason = advance(report, turn["question"], rows)
    if not reason:
        return None
    if reason == "clarify" and prior == (report.pending, report.issues):
        reason = "unresolved_reference"
    report.findings = findings(report, rows)
    report.snapshot = version(rows)
    trace.update(investigation=report.model_dump(), provider="store")
    if reason == "clarify" and os.getenv("AUTO_REPLY") == "true":
        trace["verified"] = True
        return dict(state="published", reason="delivery_clarification", reply=prompt(report, rows))
    return dict(state="review", reason=reason)


def current(db, turn, result):
    report = Report.model_validate(result["trace"]["investigation"])
    rows = store.lines(db, turn["customer_id"])
    return (
        report.pending
        and report.parent == context(db, turn).parent
        and report.snapshot == version(rows)
        and result["reply"] == prompt(report, rows)
    )
