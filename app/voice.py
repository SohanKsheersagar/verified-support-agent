"""Short, local voice turns. Audio is never stored or sent to a hosted service."""

import io
import os
import shutil
import subprocess
import threading
import wave
from functools import lru_cache
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool

from app.auth import customer
from app.db import ROOT, transaction
from app.threads import sanitize
from app.vad import has_speech

router = APIRouter()
MAX_PCM = 16000 * 2 * 30
inference = threading.BoundedSemaphore(1)


def wav(pcm, rate):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(rate)
        stream.writeframes(pcm)
    return buf.getvalue()


def whisper_args(language):
    binary = shutil.which(os.getenv("WHISPER_CPP_BIN", "whisper-cli"))
    model = ROOT / os.getenv("WHISPER_CPP_MODEL", "models/ggml-small.bin")
    if not binary or not model.is_file():
        raise HTTPException(503, "Whisper is unavailable. Type your message instead.")
    args = [binary, "-m", str(model), "-l", language, "-np", "-nt", "-f", "-"]
    vad = os.getenv("WHISPER_VAD_MODEL")
    if vad:
        if not (ROOT / vad).is_file():
            raise HTTPException(503, "Voice detector unavailable. Please type instead.")
        args.extend(["--vad", "--vad-model", str(ROOT / vad)])
    return args


def transcribe(pcm, language="en"):
    if os.getenv("VOICE_BACKEND") == "onnx":
        args = ["node", str(ROOT / "app/local_voice.cjs"), "listen", language]
        payload = pcm
    else:
        args = whisper_args(language)
        payload = wav(pcm, 16000)
    if not inference.acquire(blocking=False):
        raise HTTPException(429, "Voice service busy. Try again shortly.")
    try:
        model = os.getenv("SILERO_ONNX_MODEL")
        if model and os.getenv("VOICE_BACKEND") == "onnx":
            try:
                speech = has_speech(pcm, ROOT / model)
            except Exception:
                raise HTTPException(
                    503, "Voice detector unavailable. Type your question instead."
                ) from None
            if not speech:
                raise HTTPException(422, "No clear speech detected. Try again.")
        result = subprocess.run(args, input=payload, capture_output=True, timeout=45, check=True)
    except (OSError, subprocess.SubprocessError):
        raise HTTPException(503, "Transcription failed. Please type instead.") from None
    finally:
        inference.release()
    text = result.stdout.decode("utf-8", errors="replace").strip()
    if not text or text.upper() in ("[BLANK_AUDIO]", "[SILENCE]") or len(text) > 2000:
        raise HTTPException(422, "No clear speech detected. Try again.")
    return sanitize(text)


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


@lru_cache(maxsize=1)
def pipeline():
    from kokoro import KPipeline

    return KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")


def synthesize(text):
    text = text.replace("$7.95", "seven dollars and ninety-five cents")
    if os.getenv("VOICE_BACKEND") == "onnx":
        args = [
            "node",
            str(ROOT / "app/local_voice.cjs"),
            "speak",
            os.getenv("KOKORO_VOICE", "af_heart"),
        ]
        audio = subprocess.run(args, input=text.encode(), capture_output=True, timeout=60, check=True)
        if not audio.stdout:
            raise ValueError("Empty speech")
        return wav(audio.stdout, 24000)
    import numpy as np

    parts = pipeline()(text, voice=os.getenv("KOKORO_VOICE", "af_heart"))
    pcm = b"".join(
        (np.clip(np.asarray(audio), -1, 1) * 32767).astype("<i2").tobytes() for _, _, audio in parts
    )
    if not pcm:
        raise ValueError("No speech")
    return wav(pcm, 24000)


@router.post("/voice/play/{turn_id}")
def play(turn_id: str, user=Depends(customer)):
    with transaction() as db:
        row = db.one(
            """SELECT t.reply FROM turns t JOIN threads h ON t.thread_id=h.id
                        WHERE t.id=? AND t.state='published' AND h.customer_id=?""",
            (turn_id, user["id"]),
        )
    if not row or not row["reply"]:
        raise HTTPException(404, "Reply unavailable")
    if not inference.acquire(blocking=False):
        raise HTTPException(429, "Voice service busy")
    try:
        return Response(synthesize(row["reply"]), media_type="audio/wav")
    except Exception:
        raise HTTPException(503, "Speech unavailable. Your reply is in the chat.") from None
    finally:
        inference.release()
