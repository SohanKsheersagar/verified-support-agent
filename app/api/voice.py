"""Authenticated microphone upload and published reply playback."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from starlette.concurrency import run_in_threadpool

from app.api.auth import customer
from app.storage.db import transaction
from app.speech import opening
from app.speech.voice import inference, live_audio, sentences, synthesize, transcribe

router = APIRouter()
MAX_PCM = 16000 * 2 * 30


@router.post("/voice/transcribe")
async def recognize(request: Request, language: Literal["en", "hi"] = "en", user=Depends(customer)):
    if request.headers.get("content-type") != "application/octet-stream":
        raise HTTPException(415, "Expected mono PCM")
    samples = bytearray()
    async for chunk in request.stream():
        if len(samples) + len(chunk) > MAX_PCM:
            raise HTTPException(413, "Recording too long")
        samples.extend(chunk)
    if len(samples) < 8000 or len(samples) % 2 or not any(samples):
        raise HTTPException(422, "Record at least a quarter second of speech")
    return {"text": await run_in_threadpool(transcribe, samples, language)}


@router.post("/voice/play/{turn_id}")
def play(
    turn_id: str, request: Request, user=Depends(customer), sentence: int | None = Query(None, ge=0)
):
    with transaction() as db:
        row = db.one(
            """SELECT t.reply,t.thread_id FROM turns t JOIN threads h ON t.thread_id=h.id
                        WHERE t.id=? AND t.state='published' AND h.customer_id=?""",
            (turn_id, user["id"]),
        )
    if not row or not row["reply"]:
        raise HTTPException(404, "Reply unavailable")
    text = row["reply"]
    more = False
    if sentence is not None:
        parts = sentences(text)
        if sentence >= len(parts):
            raise HTTPException(404, "No further audio")
        more = sentence + 1 < len(parts)
        text = parts[sentence]
    headers = {"X-More-Audio": str(int(more))}
    if sentence == 0:
        token = opening.token(user["id"], row["thread_id"], text)
        headers["X-Voice-Opening"] = token
        if opening.matches(request.headers.get("x-voice-opening"), token):
            return Response(status_code=204, headers=headers)
    live_audio.set()
    if not inference.acquire(blocking=False):
        raise HTTPException(429, "Voice service busy")
    try:
        return Response(synthesize(text), media_type="audio/wav", headers=headers)
    except Exception:
        raise HTTPException(503, "Speech unavailable. Your reply is in the chat.") from None
    finally:
        inference.release()
