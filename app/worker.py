"""Lease durable turns and commit a single fenced decision per turn."""

import json
import time
import logging
import signal
import sqlite3
from uuid import uuid4

from app.agent.telemetry import span
from app.contracts import DecisionRecord
from app.storage.db import initialize, transaction

LEASE_SECONDS = 120
MAX_ATTEMPTS = 3


def _claim():
    with transaction(write=True) as db:
        now = time.time()
        # Updating the heartbeat also serializes short claim transactions.
        db.execute(
            """INSERT INTO heartbeat(id, updated) VALUES ('worker', ?)
                      ON CONFLICT(id) DO UPDATE SET updated=excluded.updated""",
            (now,),
        )
        lock = " FOR UPDATE OF t SKIP LOCKED" if db.postgres else ""
        turn = db.one(
            """SELECT t.*, h.ownership, h.customer_id, a.tier FROM turns t
                         JOIN threads h ON h.id=t.thread_id JOIN accounts a ON a.id=h.customer_id
                         WHERE t.state IN ('queued','running') AND t.due<=?
                         ORDER BY t.created,t.id LIMIT 1""" + lock,
            (now,),
        )
        if turn:
            turn["lease"] = uuid4().hex
            turn["due"] = now + LEASE_SECONDS
            turn["exhausted"] = turn["attempts"] >= MAX_ATTEMPTS
            turn["attempts"] = min(MAX_ATTEMPTS, turn["attempts"] + 1)
            db.execute(
                """UPDATE turns SET state='running', lease=?, due=?, attempts=? WHERE id=?""",
                (turn["lease"], now + LEASE_SECONDS, turn["attempts"], turn["id"]),
            )
        return turn


def _finish(turn, result):
    with transaction(write=True) as db:
        lock = " FOR UPDATE" if db.postgres else ""
        thread = db.one("SELECT ownership FROM threads WHERE id=?" + lock, (turn["thread_id"],))
        active = db.one(
            """SELECT revision FROM turns WHERE id=? AND state='running'
                           AND lease=? AND due>?""" + lock,
            (turn["id"], turn["lease"], time.time()),
        )
        if not active or active["revision"] != turn["revision"]:
            return
        state = result["state"]
        reason = result["reason"]
        owner = thread["ownership"]
        if owner == "escalate" or (owner and state != "escalate"):
            state, reason = owner, "Staff owns this thread"
        if state == "published":
            from app.knowledge.catalog import current
            from app.agent.memory import current as current_reference

            binding = result["trace"].get("memory")
            if binding and not current_reference(db, turn, binding):
                valid = False
            elif result["trace"].get("template") == "recap":
                from app.agent.recap import summary

                valid = not result.get("source") and result["reply"] == summary(db, turn)
            elif "investigation" in result["trace"]:
                from app.agent.investigation import current as current_report

                valid = current_report(db, turn, result)
            elif "plan" in result["trace"]:
                from app.agent.plan_execution import current as current_plan

                valid = current_plan(db, turn, result)
            elif "lookup" in result["trace"]:
                from app.commerce.lookup import current_lookup

                valid = current_lookup(
                    db, dict(turn, question=binding["reference"]) if binding else turn, result
                )
            elif result["trace"].get("retrieval") == "hybrid":
                from app.agent.manual import current as current_manual

                valid = current_manual(result["source"], result["trace"], result["reply"])
            else:
                from app.agent.policy import CLARIFY

                source = result["source"]
                valid = current(source, result["trace"], result["reply"]) and (
                    bool(source) or result["reply"] == CLARIFY
                )
            if not result["reply"] or not valid:
                result["trace"]["verified"] = False
                state, reason = "review", "Publication evidence unavailable"
        if state in ("review", "escalate"):
            db.execute("UPDATE threads SET ownership=? WHERE id=?", (state, turn["thread_id"]))
        elif state not in ("queued", "published"):
            raise ValueError("Unknown worker decision")
        if state in ("review", "escalate") and result.get("checkpoint"):
            db.execute("INSERT INTO graph_pauses VALUES (?,?)", (turn["id"], result["checkpoint"]))
        now = time.time()
        trace = result.get("trace", {})
        if state in ("review", "escalate"):
            from app.storage import tickets

            tickets.attach(db, turn, trace, state, reason)
        trace["decision"] = DecisionRecord(
            turn_id=turn["id"],
            customer_id=turn["customer_id"],
            state=state,
            reason=reason or state,
            answer=result.get("reply") if state == "published" else None,
            llm_answer=trace.pop("llm_answer", None),
            verified=bool(trace.get("verified") and reason != "Publication evidence unavailable"),
        ).model_dump()
        trace.update(
            attempt=turn["attempts"],
            wait_ms=round((turn["due"] - LEASE_SECONDS - turn["created"]) * 1000),
        )
        db.execute(
            """UPDATE turns SET state=?,reason=?,reply=?,source=?,draft=?,trace=?,
                      due=?,lease=NULL,finished=?,revision=revision+1 WHERE id=?""",
            (
                state,
                reason,
                result.get("reply", "") if state == "published" else "",
                result.get("source", "") if state == "published" else "",
                result.get("draft", "") if state != "escalate" else "",
                json.dumps(trace),
                now + turn["attempts"] if state == "queued" else 0,
                None if state == "queued" else now,
                turn["id"],
            ),
        )


def process_one(engine=None):
    turn = _claim()
    if not turn:
        return False
    try:
        if turn["exhausted"]:
            raise RuntimeError("Lease attempts exhausted")
        if engine is None:
            from app.agent.engine import evaluate as engine
        with span("turn") as root:
            result = engine(turn)
            if result["state"] not in ("published", "review", "escalate"):
                raise ValueError("Unexpected decision")
            if root:
                root.set_attribute("support.proposed_state", result["state"])
                root.set_attribute("support.attempt", turn["attempts"])
            _finish(turn, result)
    except Exception:
        retry = turn["attempts"] < MAX_ATTEMPTS
        _finish(turn, {"state": "queued" if retry else "review", "reason": "Worker evaluation failed"})
    return True


def serve():
    import psycopg
    from app.storage.queue import wait_for_work

    stopping = False

    def stop(signum, frame):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    while not stopping:
        try:
            if not process_one():
                wait_for_work()
        except (sqlite3.OperationalError, psycopg.OperationalError):
            logging.warning("Worker database unavailable. Retrying in five seconds.")
            time.sleep(5)


if __name__ == "__main__":
    import os
    from app.agent.warmup import prepare

    initialize()
    if os.getenv("SUPPORT_SHOWCASE") == "true":
        prepare()
    serve()
