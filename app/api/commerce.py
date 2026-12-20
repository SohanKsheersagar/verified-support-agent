"""Customer reads derive identity from the session. Staff actions use separate endpoints."""

import os

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.api.identity import external
from app.api.auth import customer, staff, start_session
from app.commerce.records import Line
from app.commerce import actions, policy, store
from app.contracts import Contract, Text
from app.privacy import SECRET
from app.settings import ROOT
from app.storage.db import transaction

router = APIRouter()


def showcase():
    return (
        not external()
        and os.getenv("SUPPORT_SHOWCASE") == "true"
        and not os.getenv("DATABASE_URL")
        and os.getenv("SUPPORT_DB") == str(ROOT / ".local/showcase.sqlite3")
    )


@router.get("/demo/customers")
def profiles():
    if not showcase():
        return []
    with transaction() as db:
        return [
            p
            for p in db.all("SELECT id,name FROM accounts WHERE role='customer' ORDER BY id")
            if p["id"] in store.PROFILES
        ]


@router.post("/demo/customers/{key}")
def select(key: str, request: Request, response: Response):
    if not showcase() or key not in store.PROFILES:
        raise HTTPException(404, "Demo unavailable")
    with transaction() as db:
        user = db.one("SELECT id,name,role,tier FROM accounts WHERE role='customer' AND id=?", (key,))
    if not user:
        raise HTTPException(404, "Customer unavailable")
    return start_session(user, request, response)


class Receipt(Contract):
    id: Text
    state: Text


@router.get("/orders", response_model=list[Line])
def orders(user=Depends(customer)):
    with transaction() as db:
        return store.lines(db, user["id"])


@router.post("/items/{key}/preview", response_model=policy.Offer)
def preview(key: str, data: policy.RequestDetails, user=Depends(customer)):
    with transaction() as db:
        return policy.preview(actions.owned_line(db, user["id"], key), data)


@router.post("/items/{key}/confirm", response_model=Receipt)
def confirm(key: str, data: actions.Confirmation, user=Depends(customer)):
    with transaction(True) as db:
        return actions.confirm(db, user["id"], key, data)


@router.get("/admin/requests")
def requests(user=Depends(staff)):
    with transaction() as db:
        return db.all("""SELECT s.*,l.item,l.order_id,l.unit_cents,o.customer_id,o.membership
                 FROM service_cases s JOIN order_lines l ON l.id=s.line_id
                 JOIN orders o ON o.id=l.order_id WHERE s.state IN
                 ('return_created','staff_review','awaiting_approval') ORDER BY s.created""")


@router.post("/admin/requests/{key}")
def resolve(key: str, data: actions.Decision, user=Depends(staff)):
    if SECRET.search(data.note):
        raise HTTPException(422, "Remove sensitive information from this note.")
    with transaction(True) as db:
        return actions.decide_case(db, key, user["id"], data)
