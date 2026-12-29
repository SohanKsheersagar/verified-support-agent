import asyncio
import os
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import identity, admin, auth, threads, voice, commerce
from app.knowledge.catalog import approved_block, catalog, public_articles
from app.settings import ROOT
from app.storage.db import initialize, transaction


@asynccontextmanager
async def lifespan(app):
    if identity.external():
        identity.issuer()
    initialize()
    from app.speech.voice import shutdown, warmup

    task = asyncio.create_task(asyncio.to_thread(warmup))
    try:
        yield
    finally:
        await task
        await asyncio.to_thread(shutdown)


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
hosts = ["localhost", "127.0.0.1", "testserver"]
if identity.external() and os.getenv("SUPPORT_HOST"):
    host = os.environ["SUPPORT_HOST"]
    if "*" in host or "/" in host:
        raise RuntimeError("Set a single explicit SUPPORT_HOST")
    hosts = [host]
app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)


@app.get("/ready")
def ready():
    try:
        with transaction() as db:
            pulse = db.one("SELECT updated FROM heartbeat WHERE id='worker'")
        if pulse and 0 <= time.time() - pulse["updated"] <= 150:
            return {"ready": True}
    except Exception:
        pass
    return JSONResponse({"ready": False}, 503)


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    return JSONResponse({"detail": "Please check your details and try again."}, 422)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method != "GET":
        if request.url.path != "/voice/transcribe":
            length = request.headers.get("content-length", "")
            if not length.isascii() or not length.isdigit() or len(length) > 8 or int(length) > 32768:
                return JSONResponse({"detail": "Please send a shorter request."}, 413)
        origin = request.headers.get("origin")
        if origin and origin != str(request.base_url).rstrip("/"):
            return JSONResponse({"detail": "Invalid origin"}, 403)
        if request.headers.get("x-support") != "1":
            return JSONResponse({"detail": "Missing application header"}, 403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; media-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/articles/{key}", response_class=PlainTextResponse)
def article(key: str, user=Depends(auth.current)):
    if "#" in key:
        from app.knowledge.passages import article as passage

        entry = passage(key)
        if not entry:
            raise HTTPException(404, "Source unavailable")
        return entry["title"] + "\n\n" + entry["answer"]
    item = approved_block(key, public_articles(catalog()))
    if not item:
        raise HTTPException(404, "Source unavailable")
    return item["title"] + "\n\n" + item["answer"]


app.include_router(commerce.router)
app.include_router(admin.router)
app.include_router(voice.router)
app.include_router(auth.router)
app.include_router(threads.router)
app.mount("/", StaticFiles(directory=ROOT / "ui", html=True))
