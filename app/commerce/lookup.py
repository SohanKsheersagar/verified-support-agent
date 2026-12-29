"""Authorized order reads and deterministic, customer-facing facts."""

import re
from typing import Literal
from pydantic import Field

from app.commerce import store, policy
from app.contracts import Contract, Text
from app.knowledge.catalog import version

REFERENCE = re.compile(r"\bTH[- ]?(\d{4})\b", re.I)
LOOKUPS = {"order_status", "refund_status", "return_check"}


ReadIntent = Literal["order_status", "refund_status", "return_check", "order_history"]


class Lookup(Contract):
    customer_id: Text
    intent: ReadIntent
    order_id: str | None
    membership_at_purchase: str | None
    policy_version: str | None
    policy_wording: str | None
    records: list[str]
    snapshot: Text
    answer: Text = Field(max_length=2000)
    failed_refund: bool
    llm_answer: None = None


def references(text):
    return sorted({"TH-" + value for value in REFERENCE.findall(text)})


def question_only(text):
    return " ".join(REFERENCE.sub(" ", text).split())


def item_aliases(rows):
    aliases = {}
    for row in rows:
        name = row["item"]
        for alias in (name, name.split()[-1]):
            aliases.setdefault(alias.casefold(), set()).add(name)
    names = sorted(aliases, key=len, reverse=True)
    pattern = re.compile(r"\b(?:" + "|".join(map(re.escape, names)) + r")\b", re.I)
    return aliases, pattern


def order_intro(key):
    return f"Order {key}. "


def render(row, intent):
    item = row["item"]
    if intent == "order_status":
        tracking = f' Tracking number {row["tracking"]}.' if row["tracking"] else ""
        when = f' on {row["delivered"]}' if row["delivered"] else ""
        plural = item.endswith("s")
        verb = "are" if plural else "is"
        status = {
            "Delivered": "were delivered" if plural else "was delivered",
            "In transit": f"{verb} on the way",
            "Processing": f"{verb} being prepared",
        }.get(row["status"], row["status"])
        return f"Your {item} {status}{when}.{tracking}"
    if intent == "refund_status":
        refunds = [
            f'{policy.money(c["refund_cents"])} · {c["refund_status"]} as of {c["updated"]}.'
            for c in row["cases"]
            if c["refund_status"]
        ]
        if refunds:
            return item + " — " + " ".join(refunds)
        if any(c["state"] == "awaiting_approval" for c in row["cases"]):
            return f"The refund for {item} is waiting for staff approval."
        return f"I don’t see a recorded refund for {item} yet."
    limit = policy.deadline(row)
    if policy.remaining(row) < 1:
        return f"{item} already has a request. Check My orders for the latest update."
    if row["final_sale"]:
        return f"{item} was final sale. Our team would need to review an exception."
    if not limit or not policy.policy_text(row):
        return f"I can’t confirm a return window for {item} yet."
    if store.today() > limit:
        return f"The return window for {item} closed on {limit}. You can ask for a review."
    return (
        f"The {item} must be unused with tags and in original condition. "
        f"You have until {limit} to request a return. "
        "In My orders, choose the item to check the fee before confirming."
    )


def history(db, customer_id):
    rows = store.lines(db, customer_id)
    groups = {}
    for row in rows:
        groups.setdefault(row["order_id"], []).append(row["item"])
    recent = list(groups)[:3]
    entries = [f"{key} includes {', '.join(groups[key])}." for key in recent]
    answer = "I couldn't find any orders on your account."
    if entries:
        answer = (
            "Here are your recent orders. " + " ".join(entries) + " Which item would you like to check?"
        )
        if len(answer) > 1800:
            answer = "Which order should I check? The full list is in My orders."
    return Lookup(
        customer_id=customer_id,
        intent="order_history",
        order_id=None,
        membership_at_purchase=None,
        policy_version=None,
        policy_wording=None,
        records=[r["id"] for r in rows if r["order_id"] in recent],
        snapshot=version(rows),
        answer=answer,
        failed_refund=False,
    )


def lookup(db, customer_id, question, intent, line_id=None, focus=""):
    if intent == "order_history":
        return history(db, customer_id)
    ids = references(question)
    rows = store.lines(db, customer_id, line_id=line_id, order_id=ids[0] if len(ids) == 1 else None)
    if rows and focus and not line_id:
        aliases, pattern = item_aliases(rows)
        mentioned = {name for word in pattern.findall(focus) for name in aliases[word.casefold()]}
        if mentioned:
            rows = [r for r in rows if r["item"] in mentioned]
    keys = sorted({r["order_id"] for r in rows})
    if len(ids) > 1 or len(keys) > 1 or re.search(r"\d", question_only(question)):
        # Offer only scoped choices, without exposing shipping or payment details.
        choices = list(dict.fromkeys(row["item"] for row in rows))
        answer = "Which order should I check?"
        if 1 < len(choices) <= 5:
            answer += " You can say the item name or order number. I see " + ", ".join(choices) + "."
        else:
            answer += " Please give the order number from My orders."
        rows = []
    elif not keys:
        answer = "I couldn’t match that to your account. Could you check the order number in My orders?"
    else:
        answer = order_intro(keys[0]) + " ".join(render(row, intent) for row in rows)
    wording = policy.policy_text(rows[0]) if rows and intent == "return_check" else None
    return Lookup(
        customer_id=customer_id,
        intent=intent,
        order_id=rows[0]["order_id"] if rows else None,
        membership_at_purchase=rows[0]["membership"] if rows else None,
        policy_version=policy.VERSION if wording else None,
        policy_wording=wording,
        failed_refund=any(c["refund_status"] == "Failed" for row in rows for c in row["cases"]),
        records=[r["id"] for r in rows],
        snapshot=version(rows),
        answer=answer,
    )


def current_lookup(db, turn, result):
    record = Lookup.model_validate(result["trace"]["lookup"])
    fresh = lookup(db, turn["customer_id"], turn["question"], record.intent)
    return fresh == record and result["reply"] == fresh.answer
