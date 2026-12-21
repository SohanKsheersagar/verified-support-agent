"""Resolve a single explicit follow-up from a recent verified turn in this thread."""

import json
import re

from app.agent.context import covered
from app.agent.policy import normalize
from app.commerce.lookup import LOOKUPS, REFERENCE
from app.knowledge.passages import article
from app.storage.db import transaction

MAX_GAP = 30 * 60
PRONOUN = re.compile(r"\b(?:it|this product|that product)\b", re.I)


def previous(db, turn):
    row = db.one(
        """SELECT t.id,t.state,t.source,t.reviewer,t.trace
                FROM threads h JOIN turns t ON t.thread_id=h.id
                WHERE h.customer_id=? AND h.id=? AND t.created<? AND t.created>=?
                ORDER BY t.created DESC,t.id DESC LIMIT 1""",
        (turn["customer_id"], turn["thread_id"], turn["created"], turn["created"] - MAX_GAP),
    )
    if not row or row["state"] != "published" or row["reviewer"] is not None:
        return None
    trace = json.loads(row["trace"])
    if trace.get("verified") is not True:
        return None
    return row, trace


def resolve(db, turn, reason):
    found = previous(db, turn)
    if not found:
        return None
    row, trace = found
    question = turn["question"]
    source = row["source"]
    prior = trace.get("lookup", {})
    base = {"from_turn": row["id"], "original_intent": reason}
    if reason == "uncertain" and REFERENCE.fullmatch(normalize(question)):
        if prior.get("intent") in LOOKUPS and prior.get("order_id") is None:
            return dict(base, intent=prior["intent"], reference=normalize(question).upper())
    if len({check["order_id"] for check in trace.get("checks", [])}) > 1:
        return None
    if reason in LOOKUPS and prior.get("order_id"):
        # An unqualified "it" cannot distinguish items across a split shipment.
        if (
            normalize(question) in {"can i return it", "where is it"}
            and len(prior.get("records", [])) != 1
        ):
            return None
        if normalize(question) in {
            "can i return it",
            "can i return that order",
            "where is the refund for that order",
            "where is it",
        }:
            if normalize(question) in {"can i return it", "where is it"}:
                base["line"] = prior["records"][0]
            return dict(base, intent=reason, reference=prior["order_id"])
    if reason == "uncertain" and "#" in source and PRONOUN.search(question):
        item = article(source)
        if item and item["version"] == trace.get("version"):
            sku = source.split("#")[0]
            expanded = PRONOUN.sub(sku, question, count=1)
            if any(
                covered(expanded, sku + "#" + section) for section in ("care", "specs", "compatibility")
            ):
                return dict(base, intent=reason, reference=sku)
    return None


def follow_up(turn, reason, trace):
    """Keep full-message triage authoritative. Only resolve a bounded, single reference."""
    if not all(turn.get(k) for k in ("thread_id", "customer_id", "created")):
        return turn, reason
    q = turn["question"]
    if reason in LOOKUPS and not re.search(r"\b(?:it|that order)\b", q, re.I):
        return turn, reason
    if reason not in LOOKUPS and not (
        reason == "uncertain" and (PRONOUN.search(q) or REFERENCE.fullmatch(normalize(q)))
    ):
        return turn, reason
    with transaction() as db:
        binding = resolve(db, turn, reason)
    if not binding:
        return turn, reason
    trace["memory"] = binding
    ref = binding["reference"]
    expanded = ref if binding["intent"] in LOOKUPS else PRONOUN.sub(ref, q, count=1)
    return dict(turn, question=expanded), binding["intent"]


def current(db, turn, binding):
    return resolve(db, turn, binding["original_intent"]) == binding


def recent(db, turn):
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
        if trace.get("verified"):
            yield row["id"], trace
