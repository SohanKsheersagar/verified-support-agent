"""Thread lock serializes handoff and release. Source turns remain the durable case record."""

import json
import time
from uuid import uuid4

from pydantic import ValidationError

from app.commerce import store
from app.commerce.lookup import references


def attach(db, turn, trace, state, reason):
    thread = turn["thread_id"]
    ticket = db.one("SELECT id FROM support_tickets WHERE thread_id=? AND closed IS NULL", (thread,))
    priority = "urgent" if state == "escalate" else "standard"
    if not ticket:
        key = "SUP-" + uuid4().hex[:16].upper()
        db.execute(
            "INSERT INTO support_tickets(id,thread_id,opened,priority,reason) VALUES (?,?,?,?,?)",
            (key, thread, time.time(), priority, reason),
        )
    else:
        key = ticket["id"]
        if priority == "urgent":
            db.execute("UPDATE support_tickets SET priority='urgent' WHERE id=?", (key,))
    db.execute("INSERT INTO ticket_turns(turn_id,ticket_id) VALUES (?,?)", (turn["id"], key))
    trace["ticket_id"] = key


def close(db, thread, actor):
    db.execute(
        "UPDATE support_tickets SET closed=?,closed_by=? WHERE thread_id=? AND closed IS NULL",
        (time.time(), actor, thread),
    )


def _step(turn):
    trace = json.loads(turn.pop("trace"))
    lookup = trace.get("lookup") or {}
    turn.update(
        investigation=trace.get("investigation"),
        checks=trace.get("checks", []),
        actions=trace.get("plan", {}).get("actions", []),
        next_step=trace.get("next_step"),
        lookup=lookup.get("answer"),
        policy=lookup.get("policy_wording"),
        version=lookup.get("policy_version") or trace.get("policy"),
        evidence=trace.get("evidence"),
        candidates=trace.get("retrieved", [])[:5],
        decision=trace.get("human_decision"),
        order_id=lookup.get("order_id"),
    )
    return turn


def brief(db, row):
    ticket = db.one(
        """SELECT s.*,a.name,a.tier FROM ticket_turns m JOIN support_tickets s ON s.id=m.ticket_id
           JOIN threads h ON h.id=s.thread_id JOIN accounts a ON a.id=h.customer_id
           WHERE m.turn_id=? AND h.id=?""",
        (row["id"], row["thread_id"]),
    )
    if not ticket:
        return None
    turns = db.all(
        """SELECT t.id,t.created,t.channel,t.question,t.reason,t.trace,t.reviewer,t.reply,
           m.ticket_id FROM turns t LEFT JOIN ticket_turns m ON m.turn_id=t.id WHERE t.thread_id=? AND t.created > COALESCE(
           (SELECT MAX(closed) FROM support_tickets WHERE thread_id=? AND closed<?),0)
           AND t.created<=? ORDER BY t.created,t.id""",
        (row["thread_id"], row["thread_id"], ticket["opened"], ticket["closed"] or time.time()),
    )
    steps = [_step(t) for t in turns]
    orders = set()
    for step in steps:
        orders.update(references(step["question"]))
        orders.add(step["order_id"])
        orders.update(check["order_id"] for check in step["checks"])
        orders.add((step["investigation"] or {}).get("order_id"))
    ticket["steps"] = steps
    ticket["requests"] = [s["question"] for s in steps if s["ticket_id"] == ticket["id"]]
    ticket["records"] = []
    if any(orders):
        try:
            ticket["records"] = [
                line for line in store.lines(db, row["customer_id"]) if line["order_id"] in orders
            ]
        except ValidationError:
            ticket["record_error"] = "Invalid store record. Recheck with operations before answering."
        if not ticket["records"] and "record_error" not in ticket:
            ticket["record_error"] = "No matching order found on this account."

    investigation = next((s["investigation"] for s in reversed(steps) if s["investigation"]), {})
    ticket["actions"] = sorted({name for step in steps for name in step["actions"]})
    if ticket["closed"]:
        action = "Closed by " + ticket["closed_by"]
    elif ticket["priority"] == "urgent":
        action = "Review the urgent report first. Follow the escalation policy and protect credentials."
    elif ticket["reason"] == "failed_refund":
        action = "Check settlement with payments before considering any retry."
    elif ticket["actions"]:
        action = "Confirm the intended items and check fulfillment restrictions before taking action."
    elif ticket["reason"] == "unresolved_order":
        action = "Confirm the order number with the customer before discussing any order details."
    elif investigation.get("pending"):
        action = "Confirm the outstanding detail with the customer."
    elif investigation:
        action = "Check each reported item against its shipment and existing requests before offering a remedy."
    else:
        action = "Check the request against current evidence and record a decision before replying."
    ticket["next_action"] = action
    ticket["investigation"] = investigation
    return ticket
