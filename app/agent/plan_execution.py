"""Each LangGraph store visit performs one read and reassesses what is still needed."""

import os
from time import perf_counter

from app.agent.planner import Plan, Read, resume, order_view
from app.commerce.lookup import Lookup, lookup, order_intro, references
from app.storage.db import transaction


def read(db, turn, call):
    question = turn["question"]
    focus = question if len(references(question)) <= 1 else ""
    return lookup(db, turn["customer_id"], call.order, call.tool, line_id=call.line, focus=focus)


def compose(records):
    if any(not r.order_id for r in records):
        return next(r.answer for r in records if not r.order_id)
    groups = {}
    for record in records:
        key = record.order_id
        intro = order_intro(key)
        groups.setdefault(intro, []).append(record.answer.removeprefix(intro))
    return "\n\n".join(intro + " ".join(facts) for intro, facts in groups.items())


def decide(plan, records):
    if any(r.intent == "refund_status" and r.failed_refund for r in records):
        return "failed_refund"
    if plan.hold:
        return plan.hold
    if any(r.intent == "return_check" and r.records and not r.policy_wording for r in records):
        return "missing_evidence"
    if any(not r.order_id for r in records) and (plan.parent or len({c.order for c in plan.calls}) > 1):
        return "unresolved_order"
    if len(compose(records)) > 2000:
        return "answer_too_long"
    if os.getenv("AUTO_REPLY") != "true":
        return "approval_required"
    return ""


def store(s):
    trace, turn = s["trace"], s["turn"]
    plan = Plan.model_validate(trace["plan"])
    checks = list(trace["checks"])
    call = plan.calls[len(checks)]
    started = perf_counter()
    with transaction() as db:
        record = read(db, turn, call)
    checks.append(record.model_dump())
    timings = [*trace.get("read_ms", []), round((perf_counter() - started) * 1000, 2)]
    trace.update(checks=checks, lookup=checks[0], read_ms=timings, provider="store", input_tokens=0)
    # Failed settlements need shipment and policy context for the reviewer.
    if call.tool == "refund_status" and record.failed_refund:
        for tool in ("order_status", "return_check"):
            extra = Read(tool=tool, order=record.order_id, line=call.line)
            if extra not in plan.calls and len(plan.calls) < 6:
                plan.calls.append(extra)
        trace["plan"] = plan.model_dump()
    if len(checks) < len(plan.calls):
        return {"branch": "store"}
    records = [Lookup.model_validate(item) for item in checks]
    reason = decide(plan, records)
    trace["verified"] = reason in ("", "approval_required")
    if reason:
        trace["next_step"] = "staff"
        if plan.manual:
            from app.knowledge.hybrid import search

            hits = search(plan.manual)
            trace.update(
                retrieval="hybrid",
                accepted=hits["accepted"],
                retrieved=[h["id"] for h in hits["hits"][:5]],
            )
        draft = compose(records) if reason == "approval_required" else ""
        return {"result": dict(state="review", reason=reason, draft=draft)}
    trace["next_step"] = "answer" if all(r.order_id for r in records) else "ask_order"
    reason = records[0].intent if len(records) == 1 else "combined_lookup"
    return {"result": dict(state="published", reason=reason, reply=compose(records))}


def current(db, turn, result):
    trace = result["trace"]
    plan = Plan.model_validate(trace["plan"])
    if plan.view and order_view(db, turn, plan.view) != plan:
        return False
    if plan.parent and resume(db, turn) != plan:
        return False
    records = [read(db, turn, call) for call in plan.calls]
    return (
        [r.model_dump() for r in records] == trace["checks"]
        and not decide(plan, records)
        and result["reply"] == compose(records)
    )
