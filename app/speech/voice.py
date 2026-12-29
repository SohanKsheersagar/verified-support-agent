"""Short, local voice turns. Audio is never stored or sent to a hosted service."""

import io
import os
import re
import shutil
import subprocess
import threading
import wave
from datetime import date
from functools import lru_cache

from fastapi import HTTPException

from app.settings import ROOT
from app.knowledge.catalog import catalog, current, public_articles, version
from app.privacy import sanitize
from app.speech.vad import has_speech, session
from app.speech.worker import recognize, speaker, shutdown as close_workers

inference = threading.BoundedSemaphore(1)
recognition = threading.BoundedSemaphore(1)
live_audio = threading.Event()


def shutdown():
    live_audio.clear()
    close_workers()
    _public_audio.cache_clear()


def warmup():
    """Preload optional local weights. Text remains usable if voice isn't installed."""
    if os.getenv("VOICE_BACKEND") != "onnx":
        return False
    try:
        if model := os.getenv("SILERO_ONNX_MODEL"):
            session(ROOT / model)
        recognize()
        speaker.request()
        if os.getenv("VOICE_PRELOAD") == "true":
            prime_public()
    except Exception:
        return False
    return True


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
    live_audio.set()
    onnx = os.getenv("VOICE_BACKEND") == "onnx"
    if not recognition.acquire(blocking=False):
        raise HTTPException(429, "Voice service busy. Try again shortly.")
    try:
        model = os.getenv("SILERO_ONNX_MODEL")
        if model and onnx:
            try:
                speech = has_speech(pcm, ROOT / model)
            except Exception:
                raise HTTPException(
                    503, "Voice detector unavailable. Type your question instead."
                ) from None
            if not speech:
                raise HTTPException(422, "No clear speech detected. Try again.")
        if onnx:
            output = recognize(pcm, language)
        else:
            output = subprocess.run(
                whisper_args(language),
                input=wav(pcm, 16000),
                capture_output=True,
                timeout=45,
                check=True,
            ).stdout
    except (OSError, subprocess.SubprocessError):
        raise HTTPException(503, "Transcription failed. Please type instead.") from None
    finally:
        recognition.release()
    text = output.decode("utf-8", errors="replace").strip()
    if not text or text.upper() in ("[BLANK_AUDIO]", "[SILENCE]") or len(text) > 2000:
        raise HTTPException(422, "No clear speech detected. Try again.")
    return sanitize(text)


@lru_cache(maxsize=1)
def pipeline():
    from kokoro import KPipeline

    return KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")


def _speak(text, voice):
    pcm = speaker.request(text.encode(), voice)
    if not pcm or len(pcm) % 2:
        raise ValueError("Invalid speech")
    return wav(pcm, 24000)


_public_audio = lru_cache(maxsize=24)(_speak)


def sentences(text):
    # Keep decimal prices, dates and tracking codes together.
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    # Start a long answer at a natural clause break without splitting prices or identifiers.
    if len(parts[0]) > 100:
        for pause in re.finditer(r"(?<=[,;])\s+", parts[0]):
            if 28 <= pause.start() <= 82 and len(parts[0]) - pause.end() >= 20:
                parts[:1] = [parts[0][: pause.start()], parts[0][pause.end() :]]
                break
    return parts


def prime_public():
    """Only published, hash-approved public article openings. No customer history."""
    for key, item in public_articles(catalog()).items():
        if not current(key, {"version": version(item)}, item["answer"]):
            continue
        # Yield to live audio. The speech worker serializes any already-running render.
        if live_audio.is_set():
            break
        synthesize(sentences(item["answer"])[0])


def _public(text):
    for article in public_articles(catalog()).values():
        answer = article["answer"]
        if text == answer or text == sentences(answer)[0]:
            return True
    return False


def _spoken_date(match):
    # A hyphenated date can sound like a range to Kokoro. Leave identifiers intact.
    try:
        value = date.fromisoformat(match[0])
    except ValueError:
        return match[0]
    return f"{value:%B} {value.day}, {value.year}"


def synthesize(text):
    spoken = re.sub(r"(?<![\w-])\d{4}-\d{2}-\d{2}(?![\w-])", _spoken_date, text)
    spoken = spoken.replace("$7.95", "seven dollars and ninety-five cents")
    if os.getenv("VOICE_BACKEND") == "onnx":
        # Recheck approval on every hit. Personal answers never enter the shared cache.
        render = _public_audio if _public(text) else _speak
        return render(spoken, os.getenv("KOKORO_VOICE", "af_heart"))
    import numpy as np

    parts = pipeline()(spoken, voice=os.getenv("KOKORO_VOICE", "af_heart"))
    pcm = b"".join(
        (np.clip(np.asarray(audio), -1, 1) * 32767).astype("<i2").tobytes() for _, _, audio in parts
    )
    if not pcm:
        raise ValueError("No speech")
    return wav(pcm, 24000)
