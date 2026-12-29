"""Save only the synthetic Chrome call. Grade the file on disk, including the silent handoff."""

import base64
import re
import wave
from datetime import date
from difflib import SequenceMatcher

import numpy as np

from app.speech.voice import transcribe

RATE = 16000


def save(path, tracks):
    channels = []
    for offset, encoded in tracks:
        pcm = np.frombuffer(base64.b64decode(encoded, validate=True), dtype="<i2")
        channels.append(np.pad(pcm, (round(offset * RATE / 1000), 0)))
    mix = np.zeros((max(map(len, channels)), 2), dtype="<i2")
    for channel, samples in enumerate(channels):
        mix[: len(samples), channel] = samples
    with wave.open(str(path), "wb") as output:
        output.setparams((2, 2, RATE, 0, "NONE", ""))
        output.writeframes(mix.tobytes())


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def compare(expected, heard, required=()):
    for raw in re.findall(r"\b\d{4}-\d{2}-\d{2}\b", expected):
        value = date.fromisoformat(raw)
        month = value.strftime("%B")
        pattern = rf"\b{month}\s+0?{value.day}(?:st|nd|rd|th)?,?\s+{value.year}\b"
        heard, found = re.subn(pattern, raw, heard, flags=re.I)
        if not found:
            raise AssertionError(f"Missing or unclear spoken deadline {raw}")
    for order in re.findall(r"\bTH-(\d+)\b", expected):
        heard, found = re.subn(rf"\bT[. ]?H[- ]?{order}\b", f"TH-{order}", heard, flags=re.I)
        if not found:
            raise AssertionError("Wrong spoken order")
    reference, actual = words(expected), words(heard)
    similarity = SequenceMatcher(None, reference, actual).ratio()
    missing = [fact for fact in required if fact not in actual]
    if similarity < 0.8 or missing or ("not" in reference) != ("not" in actual):
        raise AssertionError(f"Playback mismatch ({similarity:.0%} word similarity), missing {missing}")
    return round(similarity, 3)


def listen(path, turns):
    with wave.open(str(path)) as stream:
        if (stream.getnchannels(), stream.getsampwidth(), stream.getframerate()) != (2, 2, RATE):
            raise ValueError("Expected stereo 16 kHz PCM")
        audio = np.frombuffer(stream.readframes(stream.getnframes()), dtype="<i2").reshape(-1, 2)
    for index, turn in enumerate(turns):
        start = round(turn["start_ms"] * RATE / 1000)
        end = round(turns[index + 1]["start_ms"] * RATE / 1000) if index + 1 < len(turns) else len(audio)
        heard = turn["playback"] = {}
        for side, expected, pcm in zip(
            ("caller", "agent"), (turn["ask"], turn["reply"]), audio[start:end].T
        ):
            loud = np.flatnonzero(np.abs(pcm.astype(float)) > 300)
            if not expected:
                if np.any(pcm):
                    raise AssertionError("Unexpected audio during handoff")
                heard[side] = "Verified silence"
                continue
            if len(loud) < 800:
                raise AssertionError(f"Missing speech from {side}")
            clip = pcm[max(0, loud[0] - 3200) : loud[-1] + 3200]
            heard[side] = transcribe(clip.tobytes())
            facts = turn["audible"] if side == "agent" else words(expected)
            heard[side + "_score"] = compare(expected, heard[side], facts)
    return round(len(audio) / RATE, 2)
