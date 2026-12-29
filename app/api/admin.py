import json
import math
import time
from collections import Counter

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from app.contracts import Contract, Text

from app.api.auth import staff
from app.storage.db import transaction
from app.storage import tickets
from app.privacy import SECRET

router = APIRouter(prefix="/admin")


@router.get("/queue")
def queue(user=Depends(staff)):
    with transaction() as db:
        rows = db.all("""SELECT t.id,t.question,t.thread_id,t.state,t.created,t.channel,t.reason,
                         h.customer_id,t.finished,t.trace,t.reviewer,m.ticket_id,f.rating,r.finding
                         FROM turns t JOIN threads h ON t.thread_id=h.id
                         LEFT JOIN reply_feedback f ON f.turn_id=t.id
                         LEFT JOIN feedback_reviews r ON r.turn_id=t.id AND r.rating_time=f.updated
                         LEFT JOIN ticket_turns m ON m.turn_id=t.id
                         ORDER BY CASE t.state WHEN 'escalate' THEN 0 WHEN 'review' THEN 1
                         WHEN 'running' THEN 2 WHEN 'queued' THEN 3 ELSE 4 END, t.created DESC""")
        worker = db.one("SELECT updated FROM heartbeat WHERE id='worker'")
        pending = db.one(
            "SELECT COUNT(*) AS n FROM service_cases WHERE state IN ('staff_review','return_created','awaiting_approval')"
        )
    counts = {}
    searches = abstentions = 0
    lookups = invalid = inputs = 0
    checked = verified = handoffs = 0
    for row in rows:
        trace = json.loads(row.pop("trace"))
        if trace.get("retrieval") == "hybrid":
            searches += 1
            abstentions += not trace.get("accepted")
        lookups += trace.get("provider") == "store"
        invalid += trace.get("decision", {}).get("reason") == "invalid_output"
        tokens = trace.get("input_tokens")
        if type(tokens) is int and tokens >= 0:
            inputs += tokens
        checked += "verified" in trace
        verified += trace.get("verified") is True
        handoffs += row.pop("reviewer") is not None or row["state"] in ("review", "escalate")
        counts[row["state"]] = counts.get(row["state"], 0) + 1
    latencies = sorted((row["finished"] - row["created"]) * 1000 for row in rows if row["finished"])

    def percentile(p):
        return round(latencies[math.ceil(len(latencies) * p) - 1]) if latencies else None

    return dict(
        turns=rows,
        manual_searches=searches,
        manual_abstentions=abstentions,
        lookups=lookups,
        invalid_outputs=invalid,
        reported_input_tokens=inputs,
        pending_requests=pending["n"],
        counts=counts,
        feedback=Counter(row["rating"] for row in rows if row["rating"]),
        findings=Counter(row["finding"] for row in rows if row["finding"]),
        unassessed=sum(
            row["rating"] in {"incorrect", "incomplete"} and not row["finding"] for row in rows
        ),
        heartbeat=worker and worker["updated"],
        verified=verified,
        checked=checked,
        handoffs=handoffs,
        decided=len(latencies),
        oldest_wait_s=round(
            max((time.time() - r["created"] for r in rows if r["state"] == "queued"), default=0)
        ),
        p95_ms=percentile(0.95),
        p50_ms=percentile(0.5),
    )


@router.get("/turns/{key}")
def detail(key: str, user=Depends(staff)):
    with transaction() as db:
        row = db.one(
            "SELECT t.*,h.customer_id FROM turns t JOIN threads h ON t.thread_id=h.id WHERE t.id=?",
            (key,),
        )
        if not row:
            raise HTTPException(404, "Unknown turn")
        row.pop("lease")
        row["feedback"] = db.one(
            """SELECT f.rating,f.updated,r.finding,r.reviewer FROM reply_feedback f
               LEFT JOIN feedback_reviews r ON r.turn_id=f.turn_id AND r.rating_time=f.updated
               WHERE f.turn_id=?""",
            (key,),
        )
        row["ticket"] = tickets.brief(db, row)
        row["trace"] = json.loads(row["trace"])
        if row["trace"].get("retrieval") == "hybrid":
            from app.knowledge.passages import article

            row["manual_candidates"] = [
                dict(source=source, **item)
                for source in row["trace"].get("retrieved", [])[:3]
                if (item := article(source))
            ]
        row["history"] = db.all(
            """SELECT question,state,reply,created FROM turns
                                   WHERE thread_id=? ORDER BY created""",
            (row["thread_id"],),
        )
    return row


class Review(Contract):
    release: bool = False
    revision: int
    reply: Text = Field(min_length=1, max_length=2000)
    reason: Text = Field(min_length=1, max_length=500)


@router.post("/turns/{key}/review")
def review(key: str, data: Review, user=Depends(staff)):
    if not data.reply.strip() or not data.reason.strip() or SECRET.search(data.reply + " " + data.reason):
        raise HTTPException(422, "Enter a reply and review reason without sensitive credentials")
    with transaction(write=True) as db:
        lock = " FOR UPDATE" if db.postgres else ""
        turn = db.one("SELECT thread_id FROM turns WHERE id=?", (key,))
        if not turn:
            raise HTTPException(404, "Unknown turn")
        thread_id = turn["thread_id"]
        db.one("SELECT id FROM threads WHERE id=?" + lock, (thread_id,))
        row = db.one("SELECT * FROM turns WHERE id=?" + lock, (key,))
        if row["revision"] != data.revision or row["state"] not in ("review", "escalate"):
            raise HTTPException(409, "Decision has changed")
        trace = json.loads(row["trace"])
        from app.agent.checkpoints import resume

        if resume(db, key, data.reply.strip()):
            trace["resumed"] = True
            trace["path"] = [*trace.get("path", []), "human"]
        trace.update(
            release_requested=data.release,
            human_decision=data.reason,
            reviewed_at=time.time(),
            initial_route=row["state"],
        )
        db.execute(
            """UPDATE turns SET state='published',reviewer=?,reply=?,revision=revision+1,
                      trace=? WHERE id=?""",
            (user["id"], data.reply.strip(), json.dumps(trace), key),
        )
        pending = db.one(
            """SELECT id FROM turns WHERE thread_id=? AND state!='published'""", (thread_id,)
        )
        if data.release and pending:
            raise HTTPException(409, "Other turns are pending. Keep the thread with staff.")
        if data.release:
            tickets.close(db, thread_id, user["id"])
            db.execute("UPDATE threads SET ownership='' WHERE id=?", (thread_id,))
    return {"state": "published"}


class Assessment(Contract):
    rating_time: float = Field(allow_inf_nan=False)
    finding: str = Field(pattern="^(speech|intent|context|retrieval|policy|answer|no_error)$")


@router.post("/turns/{key}/feedback")
def assess(key: str, data: Assessment, user=Depends(staff)):
    """Record one staff assessment per rating revision. It has no publication authority."""
    with transaction(write=True) as db:
        lock = " FOR UPDATE" if db.postgres else ""
        rating = db.one("SELECT * FROM reply_feedback WHERE turn_id=?" + lock, (key,))
        if not rating or rating["rating"] == "helpful" or rating["updated"] != data.rating_time:
            raise HTTPException(409, "Rating changed. Reopen the turn.")
        saved = db.execute(
            """INSERT INTO feedback_reviews(turn_id,rating_time,reviewer,finding,reviewed)
               VALUES (?,?,?,?,?) ON CONFLICT(turn_id,rating_time) DO NOTHING""",
            (key, data.rating_time, user["id"], data.finding, time.time()),
        )
        if not saved.rowcount:
            raise HTTPException(409, "Already assessed. Reopen the turn.")
    return {"finding": data.finding}
