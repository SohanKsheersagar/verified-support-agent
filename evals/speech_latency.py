"""Time real offline inference on the synthetic English tracking fixture."""

import os
import wave
from statistics import median
from time import perf_counter
from unittest.mock import patch

from app.knowledge.catalog import catalog, public_articles
from app.settings import ROOT
from app.speech import voice


def measure(pcm, item):
    start = perf_counter()
    text = voice.transcribe(pcm, "en")
    recognized = perf_counter()
    if text != item["question"]:
        raise ValueError("Unexpected transcript for tracking fixture")
    audio = voice.synthesize(item["answer"])
    finished = perf_counter()
    if not audio.startswith(b"RIFF") or len(audio) <= 44:
        raise ValueError("Expected speech WAV")
    return [(recognized - start) * 1000, (finished - recognized) * 1000]


def main():
    item = public_articles(catalog())["TRACK-1"]
    with wave.open(str(ROOT / "evals/audio/en_tracking.wav")) as clip:
        pcm = clip.readframes(clip.getnframes())
    voice.shutdown()
    try:
        with patch.dict(os.environ, VOICE_BACKEND="onnx"):
            cold = measure(pcm, item)
            print("Cold Whisper %.1f ms, Kokoro %.1f ms" % tuple(cold))
            warm = []
            for _ in range(3):
                voice._public_audio.cache_clear()
                warm.append(measure(pcm, item))
            print("Warm median Whisper %.1f ms, Kokoro %.1f ms" % tuple(map(median, zip(*warm))))
            start = perf_counter()
            voice.synthesize(item["answer"])
            print("Public reply cache hit %.2f ms" % ((perf_counter() - start) * 1000))
    finally:
        voice.shutdown()


if __name__ == "__main__":
    main()
