"""Synthetic English microphone variations, deterministic and independent of app recognition."""

import io
import wave

import numpy as np

from app.speech.voice import wav
from evals.proof.audio import RATE
from evals.voice import generate

ACCENTS = ("en-us", "en-gb", "en-gb-scotland")
SNR_DB = 12
TRACKING = "Where is my tracking link?"
CHARGE = "I was charged twice."


def mix(pcm, seed):
    # Synthetic ventilation noise. Calibrate over the original clip, then pad on both sides
    # to expose the endpoint detector to noise alone before and after the customer speaks.
    signal = pcm.astype(float)
    lead, tail = RATE, RATE // 2
    rng = np.random.default_rng(seed)
    size = len(signal) + lead + tail
    noise = np.convolve(rng.normal(size=size + 7), np.ones(8), mode="valid")
    t = np.arange(size) / RATE
    noise += 1.5 * np.sin(2 * np.pi * 120 * t)
    noise *= np.linalg.norm(signal) / np.linalg.norm(noise[lead:-tail]) / 10 ** (SNR_DB / 20)
    combined = np.pad(signal, (lead, tail)) + noise
    if np.max(np.abs(combined)) > 32767:
        raise ValueError("Noise mix would clip")
    return np.rint(combined).astype("<i2")


def clip(text, accent, seed=None):
    clean = generate(dict(voice=accent, spoken=text))
    if seed is None:
        return clean
    with wave.open(io.BytesIO(clean)) as stream:
        pcm = np.frombuffer(stream.readframes(stream.getnframes()), dtype="<i2")
    return wav(mix(pcm, seed).tobytes(), RATE)
