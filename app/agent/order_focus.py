"""Resolve an owned item or anaphora before a read. A binding cannot authorize a write."""

import re

from app.agent.intent import classify
from app.agent.policy import split_requests
from app.commerce import store
from app.commerce.lookup import LOOKUPS, item_aliases, references

ORDER_REF = re.compile(r"\b(it|its|that order|this order|that item|this item)\b", re.I)


def named_item(db, turn, reason):
    text = turn["question"]
    if references(text) or len(split_requests(text)) != 1 or re.search(r"\d", text):
        return None
    rows = store.lines(db, turn["customer_id"])
    if not rows:
        return None
    aliases, pattern = item_aliases(rows)
    matches = pattern.findall(text)
    if len(matches) != 1:
        return None
    selected = [r for r in rows if r["item"] in aliases[matches[0].casefold()]]
    if len(selected) != 1:
        return None
    intent = classify(pattern.sub("order", text)).label if reason == "uncertain" else reason
    if reason == intent == "uncertain" and len(text.split()) <= 9:
        masked = pattern.sub("item", text)
        if classify(masked, allow_correction=True).label == "item_correction":
            intent = "item_correction"
    if intent in LOOKUPS | {"item_correction"}:
        row = selected[0]
        return dict(original_intent=reason, intent=intent, reference=row["order_id"], line=row["id"])


def order_reference(text, reason, prior):
    match = ORDER_REF.search(text)
    if not match or not prior.get("order_id") or re.search(r"\d", text) or len(split_requests(text)) != 1:
        return None
    whole_order = match[0].casefold() in {"that order", "this order"}
    records = prior.get("records", [])
    if not whole_order and len(records) != 1:
        return None
    intent = classify(ORDER_REF.sub("my order", text)).label if reason == "uncertain" else reason
    if intent in LOOKUPS:
        return dict(intent=intent, reference=prior["order_id"], line=None if whole_order else records[0])


def select_order(db, turn, view):
    """Never guess among orders placed on the same day or multiple alternatives."""
    if view == "order_history":
        return None
    lines = store.lines(db, turn["customer_id"])
    dates = {row["order_id"]: row["placed"] for row in lines}
    if view == "latest_order" and dates:
        newest = max(dates.values())
        candidates = [key for key, date in dates.items() if date == newest]
    elif view == "other_order":
        from app.agent.memory import previous

        prior = previous(db, turn)
        if not prior:
            return None
        ids = {c["order_id"] for c in prior[1].get("checks", [])}
        if len(ids) != 1 or not ids <= dates.keys():
            return None
        candidates = list(dates.keys() - ids)
    else:
        return None
    return candidates[0] if len(candidates) == 1 else None
