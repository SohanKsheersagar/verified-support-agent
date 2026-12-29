"""Select bounded, read-only tools after whole-message policy checks."""

import re
from typing import Literal

from pydantic import Field

from app.agent import memory
from app.agent.intent import ORDER_VIEWS, STAFF_ACTIONS
from app.agent.policy import normalize
from app.commerce import store
from app.commerce.lookup import LOOKUPS, REFERENCE, ReadIntent, question_only, references
from app.contracts import Contract, Text
from app.knowledge.ranking import CODE
from app.storage.db import transaction


class Read(Contract):
    tool: ReadIntent
    order: str = Field(default="", pattern=r"^(TH-[0-9]{4})?$")
    line: str | None = None


class Plan(Contract):
    calls: list[Read] = Field(min_length=1, max_length=6)
    parent: str | None = None
    view: Literal["order_history", "latest_order", "other_order"] | None = None
    hold: Literal["", "mixed_request", "payment", "ambiguous_order", "staff_action"] = ""
    actions: list[Literal["exchange", "replacement", "address", "cancellation"]] = Field(
        default_factory=list, max_length=4
    )
    manual: Text | None = Field(default=None, max_length=400)


def pending(db, turn, switching):
    for key, trace in memory.recent(db, turn):
        if trace.get("investigation"):
            break
        if "plan" in trace:
            if trace.get("next_step") == "ask_order" or (
                switching
                and trace.get("next_step") == "answer"
                and len({c["order_id"] for c in trace["checks"]}) == 1
            ):
                return key, Plan.model_validate(trace["plan"])
            break
    return None


def resume(db, turn):
    answer = normalize(turn["question"])
    target = answer.removeprefix("what about ").removeprefix("how about ")
    previous = pending(db, turn, target != answer)
    if not previous:
        return None
    key, plan = previous
    ref = REFERENCE.fullmatch(target)
    if ref:
        selected = {"order": "TH-" + ref[1]}
    else:
        lines = store.lines(db, turn["customer_id"])
        matches = [
            row
            for row in lines
            if target.removeprefix("the ") in (row["item"].casefold(), row["item"].split()[-1].casefold())
        ]
        if len(matches) != 1:
            return None
        selected = {"order": matches[0]["order_id"], "line": matches[0]["id"]}
    if plan.view:
        return Plan(parent=key, calls=[Read(tool="order_status", **selected)])
    return Plan(parent=key, calls=[Read(tool=c.tool, **selected) for c in plan.calls])


def order_view(db, turn, view):
    from app.agent.order_focus import select_order

    order = select_order(db, turn, view)
    call = Read(tool="order_status", order=order) if order else Read(tool="order_history")
    return Plan(view=view, calls=[call])


def build(turn, decision, trace):
    if not turn.get("customer_id") or decision.reason not in LOOKUPS | STAFF_ACTIONS | {
        "mixed_request",
        "uncertain",
        "payment",
        "missing_detail",
    }:
        return None
    q = turn["question"]
    if len(q) > 400:
        return None
    if (
        decision.reason in ("uncertain", "missing_detail")
        and turn.get("thread_id")
        and turn.get("created")
    ):
        with transaction() as db:
            plan = resume(db, turn)
        if plan:
            return plan
    binding = trace.get("memory")
    if binding and binding["intent"] in LOOKUPS:
        ids = references(binding["reference"])
        if len(ids) == 1:
            return Plan(calls=[Read(tool=binding["intent"], order=ids[0], line=binding.get("line"))])
    requests = decision.requests or ((q, decision.reason),)
    labels = [label for _, label in requests]
    ids = references(q)
    shared = ids[0] if len(ids) == 1 else ""
    hold = "payment" if "payment" in labels or decision.reason == "payment" else ""
    actions = sorted(STAFF_ACTIONS.intersection(labels + [decision.reason]))
    if actions:
        hold = hold or "staff_action"
    calls = []
    manual = None
    for part, label in requests:
        if label in STAFF_ACTIONS:
            order = references(part)
            if len(order) <= 1 and (order or len(ids) <= 1):
                for tool in (
                    ("order_status", "return_check")
                    if label in {"exchange", "replacement"}
                    else ("order_status",)
                ):
                    call = Read(tool=tool, order=order[0] if order else shared)
                    if call not in calls:
                        calls.append(call)
            continue
        if label not in LOOKUPS:
            if CODE.search(question_only(part)):
                manual = part
            hold = hold or "mixed_request"
            continue
        own = references(part)
        if len(own) > 1 or (len(ids) > 1 and not own) or re.search(r"\d", question_only(part)):
            hold = "ambiguous_order"
            continue
        call = Read(tool=label, order=own[0] if own else shared)
        if call not in calls:
            calls.append(call)
    if (
        hold == "payment"
        and shared
        and len(calls) < 6
        and not any(c.tool == "refund_status" for c in calls)
    ):
        calls.append(Read(tool="refund_status", order=shared))
    if not calls:
        return None
    return Plan(calls=calls[:6], hold=hold, manual=manual, actions=actions)


def dispatch(turn, decision, trace):
    """Choose local tools, preserving separate verification for each evidence type."""
    if turn["ownership"] or turn["tier"] == "VIP":
        return None
    if decision.reason in ORDER_VIEWS:
        if not all(turn.get(k) for k in ("thread_id", "customer_id", "created")):
            return {"result": dict(state="review", reason="missing_session")}
        with transaction() as db:
            plan = order_view(db, turn, decision.reason)
    else:
        plan = build(turn, decision, trace)
    if (
        decision.reason in ("uncertain", "missing_detail")
        and (not plan or plan.hold == "mixed_request")
        and all(turn.get(k) for k in ("thread_id", "customer_id", "created"))
        and "memory" not in trace
        and len(turn["question"]) <= 400
        and not CODE.search(question_only(turn["question"]))
    ):
        from app.agent.investigation import investigate

        report = investigate(turn, trace)
        if report:
            return {"result": report}
    if plan:
        trace.update(plan=plan.model_dump(), checks=[])
        return {"branch": "store"}
    if decision.reason in LOOKUPS | STAFF_ACTIONS or decision.reason == "mixed_request":
        return {"result": dict(state="review", reason=decision.reason)}
    return None
