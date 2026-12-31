"""Resolve verified context in the active thread, then the last session of the same owner."""

import json
import re

from app.knowledge.catalog import CONVERSATION_SOURCES
from app.knowledge.ranking import CODE
from app.agent.order_focus import named_item, order_reference
from app.agent.recap import prior_thread
from app.agent.policy import normalize
from app.commerce import store
from app.commerce.lookup import LOOKUPS, REFERENCE, item_aliases
from app.knowledge.passages import article
from app.storage.db import transaction

MAX_GAP = 30 * 60
SESSION_GAP = 48 * 3600
PRONOUN = re.compile(r"\b(?:it|this product|that product)\b", re.I)


def neutral(db, owner, row, trace):
    if row["source"] in CONVERSATION_SOURCES | {"GIFT-1"} or trace.get("template") == "recap":
        return True
    # General policy questions introduce no new item. Never skip a named item or exception.
    if set(row["source"].split("+")) <= {"WINDOW", "RET-1", "INSPECT", "AMOUNT"}:
        rows = store.lines(db, owner)
        return not rows or not item_aliases(rows)[1].search(row["question"])
    return False


def history(db, turn, age, boundary=None):
    rows = db.execute(
        """SELECT t.id,t.question,t.created,t.finished,t.state,t.source,t.reviewer,t.trace,f.rating
           FROM threads h JOIN turns t ON t.thread_id=h.id
           LEFT JOIN reply_feedback f ON f.turn_id=t.id
           WHERE h.customer_id=? AND h.id=? AND t.created<?
           ORDER BY t.created DESC,t.id DESC""",
        (turn["customer_id"], turn["thread_id"], turn["created"]),
    )
    newer = turn["created"]
    has_context = False
    for row in rows:
        if boundary and (not row["finished"] or row["finished"] >= boundary):
            return
        if newer - row["created"] > age:
            return
        newer = row["created"]
        if row["state"] != "published" or row["reviewer"] is not None:
            return
        if row["rating"] in {"incorrect", "incomplete"}:
            return
        trace = json.loads(row["trace"])
        if trace.get("verified") is True:
            if neutral(db, turn["customer_id"], row, trace):
                continue
            has_context = True
            yield row, trace
        elif trace.get("template") != "clarify":
            return
    if not has_context and boundary is None:
        prior = prior_thread(db, turn)
        if prior and not prior["ownership"]:
            past = dict(turn, thread_id=prior["id"])
            yield from history(db, past, SESSION_GAP, prior["boundary"])


def previous(db, turn):
    return next(history(db, turn, MAX_GAP), None)


def resolve(db, turn, reason):
    selected = named_item(db, turn, reason)
    if selected and selected["intent"] != "item_correction":
        return selected
    found = previous(db, turn)
    if not found:
        return None
    row, trace = found
    question = turn["question"]
    source = row["source"]
    prior = trace.get("lookup", {})
    if selected:
        # A correction can repeat one verified read, never a mixed plan or an action.
        if len(trace.get("checks", [])) != 1 or prior.get("intent") not in LOOKUPS:
            return None
        return dict(selected, from_turn=row["id"], intent=prior["intent"])
    base = {"from_turn": row["id"], "original_intent": reason}
    if reason == "uncertain" and REFERENCE.fullmatch(normalize(question)):
        if prior.get("intent") in LOOKUPS and prior.get("order_id") is None:
            return dict(base, intent=prior["intent"], reference=normalize(question).upper())
    if len({check["order_id"] for check in trace.get("checks", [])}) > 1:
        return None
    reference = order_reference(question, reason, prior)
    if reference:
        return dict(base, **reference)
    if reason == "uncertain" and "#" in source and PRONOUN.search(question):
        item = article(source)
        if item and item["version"] == trace.get("version"):
            sku = source.split("#")[0]
            # Bind a pronoun only. The new question still needs fresh retrieval and coverage.
            if not sku.startswith("GUIDE-") and not CODE.search(question):
                return dict(base, intent=reason, reference=sku)
    return None


def follow_up(turn, reason, trace):
    """Keep full-message triage authoritative. Only resolve a bounded, single reference."""
    if not all(turn.get(k) for k in ("thread_id", "customer_id", "created")):
        return turn, reason
    q = turn["question"]
    if reason not in LOOKUPS | {"uncertain"} or len(q) > 400:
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
    for row, trace in history(db, turn, SESSION_GAP):
        yield row["id"], trace
