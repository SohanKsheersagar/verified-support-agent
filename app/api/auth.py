import hashlib
import secrets
import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import Field
from app.api import identity
from app.contracts import Contract

from app.storage.accounts import digest
from app.storage.db import transaction

router = APIRouter()


class Login(Contract):
    account: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


def session_id(request):
    return hashlib.sha256(request.cookies.get("session", "").encode()).hexdigest()


def current(request: Request):
    if identity.external():
        return identity.principal(request)
    with transaction() as db:
        user = db.one(
            """SELECT a.id, a.name, a.role, a.tier FROM accounts a
                         JOIN sessions s ON s.account_id=a.id WHERE s.id=? AND s.expires>?""",
            (session_id(request), time.time()),
        )
    if not user:
        raise HTTPException(401, "Sign in again")
    return user


def customer(user=Depends(current)):
    if user["role"] != "customer":
        raise HTTPException(403, "Customer access required")
    return user


def staff(user=Depends(current)):
    if user["role"] != "staff":
        raise HTTPException(403, "Staff access required")
    return user


@router.post("/login")
def login(data: Login, request: Request, response: Response):
    if identity.external():
        raise HTTPException(403, "Use your identity provider")
    with transaction() as db:
        user = db.one("SELECT * FROM accounts WHERE id=?", (data.account,))
    salt, expected = user.pop("password").split(".") if user else ("unknown", "")
    if not secrets.compare_digest(expected, digest(data.password, salt)):
        raise HTTPException(401, "Invalid account or password")
    return start_session(user, request, response)


def start_session(user, request, response):
    token = secrets.token_urlsafe(32)
    with transaction(write=True) as db:
        db.execute("DELETE FROM sessions WHERE expires<=? OR id=?", (time.time(), session_id(request)))
        db.execute(
            "INSERT INTO sessions VALUES (?,?,?)",
            (hashlib.sha256(token.encode()).hexdigest(), user["id"], time.time() + 28800),
        )
    response.set_cookie(
        "session",
        token,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="strict",
        max_age=28800,
    )
    return user


@router.get("/me")
def me(user=Depends(current)):
    return user


@router.post("/logout")
def logout(request: Request, response: Response):
    with transaction(write=True) as db:
        db.execute("DELETE FROM sessions WHERE id=?", (session_id(request),))
    response.delete_cookie("session")
    return {"ok": True}
