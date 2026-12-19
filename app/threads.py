import re
import time
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.auth import customer
from app.db import transaction

router = APIRouter()
SECRET = re.compile(
    r"(?i)\b(?:otp|cvv|pin|password|passcode|one[ -]?time (?:password|code|pin)|"
    r"verification code|security code|authentication code)\b|ओटीपी|सीवीवी|पासवर्ड|"
    r"(?:\d[ -]?){13,19}|(?<!\d)\d{6}(?!\d)"
)


def sanitize(text):
    return "Sensitive credentials withheld (OTP or card)" if SECRET.search(text) else text.strip()


class Turn(BaseModel):
    message_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    text: str = Field(min_length=1, max_length=2000)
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


@router.get("/threads/{thread_id}")
def history(thread_id: str, user=Depends(customer)):
    with transaction() as db:
        owned(db, thread_id, user)
        return db.all(
            """SELECT id,question,channel,state,created,
                         CASE WHEN state='published' THEN reply ELSE '' END AS reply,
                         CASE WHEN state='published' THEN source ELSE '' END AS source,
                         reviewer IS NOT NULL AS human FROM turns WHERE thread_id=? ORDER BY created""",
            (thread_id,),
        )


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
