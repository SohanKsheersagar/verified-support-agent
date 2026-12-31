"""Describe previous support topics without copying messages or transferring authority."""

import json
import os

from app.knowledge.catalog import CONVERSATION_SOURCES, approved_block, catalog, public_articles, version
from app.knowledge.passages import article
from app.storage.db import transaction

TOPICS = {
    "order_status": "shipment tracking",
    "return_check": "return eligibility",
    "refund_status": "refund status",
}


def topics(row, public):
    trace = json.loads(row["trace"])
    if trace.get("verified") is not True:
        return
    for check in trace.get("checks", []):
        if check.get("intent") in TOPICS:
            yield TOPICS[check["intent"]]
    if trace.get("investigation"):
        yield "a delivery issue"
    source = row["source"]
    if "#" in source:
        item = article(source)
        if item and item["version"] == trace.get("version"):
            yield item["title"] + " " + source.split("#")[1]
    elif source and source not in CONVERSATION_SOURCES:
        block = approved_block(source, public)
        if block and version(block) == trace.get("version"):
            yield block["title"]


def prior_thread(db, turn):
    # Only completed history from before this session began can supply context.
    return db.one(
        """SELECT h.id,active.created AS boundary,h.ownership FROM threads active
           JOIN threads h ON h.customer_id=active.customer_id AND h.id<>active.id
           JOIN turns t ON t.thread_id=h.id
           WHERE active.id=? AND active.customer_id=? AND t.created<active.created
           ORDER BY t.created DESC,t.id DESC LIMIT 1""",
        (turn["thread_id"], turn["customer_id"]),
    )


def summary(db, turn):
    prior = prior_thread(db, turn)
    rows = (
        db.execute(
            """SELECT source,trace FROM turns WHERE thread_id=? AND state='published'
          AND reviewer IS NULL AND NOT EXISTS (SELECT 1 FROM reply_feedback f
                         WHERE f.turn_id=turns.id AND f.rating<>'helpful')
          AND finished<? ORDER BY created DESC,id DESC""",
            (prior["id"], prior["boundary"]),
        )
        if prior
        else ()
    )
    public = public_articles(catalog())
    found = {}
    for row in rows:
        for topic in topics(row, public):
            found[topic] = True
            if len(found) == 3:
                break
        if len(found) == 3:
            break
    if not found:
        return "I don’t have a verified topic from your previous chat. What can I help with?"
    return "Last time we discussed " + ", ".join(found) + ". What would you like to revisit?"


def respond(turn, trace):
    if os.getenv("AUTO_REPLY") != "true" or not turn.get("thread_id") or not turn.get("customer_id"):
        return dict(state="review", reason="approval_required")
    with transaction() as db:
        reply = summary(db, turn)
    trace.update(template="recap", verified=True)
    return dict(state="published", reason="recap", reply=reply)
