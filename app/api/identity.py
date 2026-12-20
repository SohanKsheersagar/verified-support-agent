"""JWT access tokens from a configured issuer. Account roles stay in local SQL."""

from functools import lru_cache
import os
from urllib.parse import urlsplit

from fastapi import HTTPException, Request

from app.storage.db import transaction


def external():
    mode = os.getenv("AUTH_MODE", "demo")
    if mode not in ("demo", "bearer"):
        raise RuntimeError("Unknown authentication mode")
    return mode == "bearer"


@lru_cache(maxsize=1)
def issuer():
    import jwt

    url = os.environ["AUTH_JWKS_URL"]
    name = os.environ["AUTH_ISSUER"]
    audience = os.environ["AUTH_AUDIENCE"]
    if not audience or any(
        urlsplit(x).scheme != "https" or not urlsplit(x).hostname for x in (url, name)
    ):
        raise RuntimeError("Configure a trusted HTTPS issuer, JWKS URL and audience")
    return name, audience, jwt.PyJWKClient(url, timeout=4, lifespan=300)


def principal(request: Request):
    import jwt

    if request.url.scheme != "https":
        raise HTTPException(403, "Secure transport required")
    auth = request.headers.getlist("authorization")
    if len(auth) != 1 or len(auth[0]) > 8192 or not auth[0].startswith("Bearer "):
        raise HTTPException(401, "Access token required")
    token = auth[0][7:]
    name, audience, keys = issuer()
    try:
        header = jwt.get_unverified_header(token)
        if header.get("alg") != "RS256" or header.get("typ") != "at+jwt" or not header.get("kid"):
            raise jwt.InvalidTokenError()
        key = keys.get_signing_key_from_jwt(token).key
        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            issuer=name,
            audience=audience,
            options={"require": ["exp", "iat", "iss", "aud", "sub"]},
        )
        if not isinstance(claims["sub"], str) or not claims["sub"]:
            raise jwt.InvalidTokenError()
    except (jwt.PyJWTError, TypeError, ValueError, OverflowError):
        raise HTTPException(401, "Invalid access token") from None
    with transaction() as db:
        account = db.one(
            """SELECT a.id,a.name,a.role,a.tier FROM accounts a
            JOIN identities i ON i.account_id=a.id WHERE i.issuer=? AND i.subject=?""",
            (name, claims["sub"]),
        )
    if not account:
        raise HTTPException(403, "Account unavailable")
    return account
