"""Repeatable, transactional requests and simulated staff decisions."""

import time
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import Field
from app.contracts import Contract, Text

from app.commerce.policy import RequestDetails, preview
from app.commerce.store import lines, today


class Confirmation(RequestDetails):
    fingerprint: str = Field(pattern="^[0-9a-f]{64}$")
    confirm: bool


class Decision(Contract):
    action: Literal["accept", "decline", "inspect", "approve_refund"]
    note: Text = Field(min_length=2, max_length=300)


def owned_line(db, owner, key, lock=False):
    found = lines(db, owner, line_id=key, lock=lock)
    if not found:
        raise HTTPException(404, "Item unavailable")
    return found[0]


def confirm(db, owner, line_id, data):
    if not data.confirm:
        raise HTTPException(422, "Confirm the request first.")
    line = owned_line(db, owner, line_id, True)
    details = RequestDetails(**data.model_dump(exclude={"fingerprint", "confirm"}))
    key = "REQ-" + data.fingerprint
    old = db.one("SELECT * FROM service_cases WHERE id=? AND line_id=?", (key, line_id))
    if old:
        if (old["kind"], old["quantity"], old["reason"]) != (data.kind, data.quantity, data.reason):
            raise HTTPException(409, "Confirmation does not match the request")
        return dict(id=key, state=old["state"])
    offer = preview(line, details)
    if offer.fingerprint != data.fingerprint or offer.outcome == "blocked":
        raise HTTPException(409, "Details changed. Check the latest order and preview again.")
    state = "return_created" if offer.outcome == "eligible" else "staff_review"
    db.execute(
        """INSERT INTO service_cases(id,line_id,kind,quantity,reason,state,fee_cents,policy_version,created)
                 VALUES (?,?,?,?,?,?,?,?,?)""",
        (
            key,
            line_id,
            data.kind,
            data.quantity,
            data.reason,
            state,
            offer.fee_cents or 0,
            offer.version,
            time.time(),
        ),
    )
    db.execute(
        "INSERT INTO service_events VALUES (?,?,?,?,?,?)",
        (uuid4().hex, key, owner, "confirmed", offer.explanation, time.time()),
    )
    return dict(id=key, state=state)


def decide_case(db, key, staff_id, data):
    lock = " FOR UPDATE OF s" if db.postgres else ""
    row = db.one(
        """SELECT s.*,l.unit_cents FROM service_cases s
                  JOIN order_lines l ON l.id=s.line_id WHERE s.id=?""" + lock,
        (key,),
    )
    if not row:
        raise HTTPException(404, "Unknown request")
    state = row["state"]
    if state == "staff_review" and data.action == "accept":
        state = {"return": "return_created", "refund": "awaiting_approval"}.get(
            row["kind"], "accepted_for_processing"
        )
    elif state in ("staff_review", "return_created", "awaiting_approval") and data.action == "decline":
        state = "declined"
    elif state == "return_created" and data.action == "inspect":
        state = "awaiting_approval"
    elif state == "awaiting_approval" and data.action == "approve_refund":
        state = "refund_approved"
        amount = row["quantity"] * row["unit_cents"] - row["fee_cents"]
        if amount <= 0:
            raise HTTPException(409, "Amount requires reconciliation")
        db.execute(
            "INSERT INTO refunds VALUES (?,?,?,?,?)",
            (uuid4().hex, key, amount, "Approved, pending settlement", today().isoformat()),
        )
    else:
        raise HTTPException(409, "Request already changed or action unavailable")
    db.execute(
        "UPDATE service_cases SET state=?,decision_by=?,decision_note=?,decided=? WHERE id=?",
        (state, staff_id, data.note, time.time(), key),
    )
    db.execute(
        "INSERT INTO service_events VALUES (?,?,?,?,?,?)",
        (uuid4().hex, key, staff_id, data.action, data.note, time.time()),
    )
    return {"state": state}
