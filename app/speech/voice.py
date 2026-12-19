"""Short, local voice turns. Audio is never stored or sent to a hosted service."""

import io
import os
import shutil
import subprocess
import threading
import wave
from functools import lru_cache

from fastapi import HTTPException

from app.settings import ROOT
from app.privacy import sanitize
from app.speech.vad import has_speech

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
        args = ["node", str(ROOT / "app/speech/local_voice.cjs"), "listen", language]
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


@lru_cache(maxsize=1)
def pipeline():
    from kokoro import KPipeline

    return KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")


def synthesize(text):
    text = text.replace("$7.95", "seven dollars and ninety-five cents")
    if os.getenv("VOICE_BACKEND") == "onnx":
        args = [
            "node",
            str(ROOT / "app/speech/local_voice.cjs"),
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
