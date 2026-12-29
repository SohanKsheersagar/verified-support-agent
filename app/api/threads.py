import time
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from app.contracts import Contract, Text

from app.api.auth import customer
from app.privacy import sanitize
from app.storage.db import transaction

router = APIRouter()


class Turn(Contract):
    message_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    text: Text = Field(min_length=1, max_length=2000)
    channel: Literal["text", "voice"] = "text"


def owned(db, thread_id, user, lock=False):
    suffix = " FOR UPDATE" if lock and db.postgres else ""
    row = db.one("SELECT * FROM threads WHERE id=? AND customer_id=?" + suffix, (thread_id, user["id"]))
    if not row:
        raise HTTPException(404, "Thread unavailable")
    return row


@router.post("/threads")
def create(user=Depends(customer)):
    key = uuid4().hex
    with transaction(write=True) as db:
        db.execute(
            "INSERT INTO threads(id,customer_id,created) VALUES (?,?,?)", (key, user["id"], time.time())
        )
    return {"id": key}


@router.get("/threads")
def threads(user=Depends(customer)):
    with transaction() as db:
        return db.all(
            """SELECT t.id,t.created,(SELECT question FROM turns WHERE thread_id=t.id
                         ORDER BY created LIMIT 1) AS title FROM threads t
                         WHERE customer_id=? ORDER BY created DESC""",
            (user["id"],),
        )


class Message(Contract):
    id: Text
    question: Text = Field(max_length=2000)
    channel: Literal["text", "voice"]
    state: Literal["queued", "running", "review", "escalate", "published"]
    created: float
    reply: str = Field(max_length=2000)
    source: str
    human: bool
    ticket_id: str | None
    rating: str | None


@router.get("/threads/{thread_id}", response_model=list[Message])
def history(thread_id: str, user=Depends(customer)):
    with transaction() as db:
        owned(db, thread_id, user)
        rows = db.all(
            """SELECT id,question,channel,state,created,
                         CASE WHEN state='published' THEN reply ELSE '' END AS reply,
                         CASE WHEN state='published' THEN source ELSE '' END AS source,
                         reviewer IS NOT NULL AS human, m.ticket_id,f.rating FROM turns t
                         LEFT JOIN reply_feedback f ON f.turn_id=t.id
                         LEFT JOIN ticket_turns m ON m.turn_id=t.id WHERE thread_id=? ORDER BY created""",
            (thread_id,),
        )

    return [dict(r, human=bool(r["human"])) for r in rows]


@router.post("/threads/{thread_id}/turns", status_code=202)
def submit(thread_id: str, data: Turn, user=Depends(customer)):
    question = sanitize(data.text)
    if not question:
        raise HTTPException(422, "Enter a question")
    with transaction(write=True) as db:
        owned(db, thread_id, user, lock=True)
        old = db.one(
            "SELECT * FROM turns WHERE thread_id=? AND message_id=?", (thread_id, data.message_id)
        )
        if old:
            if (old["question"], old["channel"]) != (question, data.channel):
                raise HTTPException(409, "Message ID already used")
            return {"id": old["id"], "state": old["state"]}
        if db.one(
            "SELECT id FROM turns WHERE thread_id=? AND state IN ('queued','running')", (thread_id,)
        ):
            raise HTTPException(409, "Wait for the current turn")
        key = uuid4().hex
        db.execute(
            """INSERT INTO turns(id,thread_id,message_id,question,channel,created)
                      VALUES (?,?,?,?,?,?)""",
            (key, thread_id, data.message_id, question, data.channel, time.time()),
        )
    return {"id": key, "state": "queued"}


class Feedback(Contract):
    rating: Literal["helpful", "incorrect", "incomplete"]


@router.post("/threads/{thread_id}/turns/{turn_id}/feedback")
def rate(thread_id: str, turn_id: str, data: Feedback, user=Depends(customer)):
    with transaction(write=True) as db:
        owned(db, thread_id, user, lock=True)
        if not db.one(
            "SELECT id FROM turns WHERE id=? AND thread_id=? AND state='published'",
            (turn_id, thread_id),
        ):
            raise HTTPException(404, "Reply unavailable")
        db.execute(
            """INSERT INTO reply_feedback(turn_id,rating,updated) VALUES (?,?,?)
               ON CONFLICT(turn_id) DO UPDATE SET rating=excluded.rating,updated=excluded.updated
               WHERE reply_feedback.rating<>excluded.rating""",
            (turn_id, data.rating, time.time()),
        )
    return {"rating": data.rating}
