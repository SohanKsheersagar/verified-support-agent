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


def interruption(audio, boundary):
    # Measure on the saved stereo signal. Browser status alone cannot prove barge-in.
    window = audio[boundary:].astype(float)
    bins = window[: len(window) // 320 * 320].reshape(-1, 320, 2)
    active = np.sqrt(np.mean(bins**2, axis=1)) > 300
    caller = np.flatnonzero(active[:, 0])
    if len(caller) < 12:
        raise AssertionError("Missing interrupting speech")
    onset = int(caller[0])
    overlap = np.flatnonzero(active[:, 0] & active[:, 1])
    prior = np.flatnonzero(active[: caller[-1] + 1, 1])
    if len(overlap) < 2 or overlap[0] > onset + 5:
        raise AssertionError("Caller did not interrupt audible playback")
    stop_ms = (int(prior[-1]) - onset + 1) * 20
    if stop_ms > 600 or active[caller[-1] + 1 : caller[-1] + 6, 1].any():
        raise AssertionError("Playback continued during the new question")
    return boundary + (int(prior[-1]) + 1) * 320, dict(overlap_ms=len(overlap) * 20, stop_ms=stop_ms)


def listen(path, turns):
    with wave.open(str(path)) as stream:
        if (stream.getnchannels(), stream.getsampwidth(), stream.getframerate()) != (2, 2, RATE):
            raise ValueError("Expected stereo 16 kHz PCM")
        audio = np.frombuffer(stream.readframes(stream.getnframes()), dtype="<i2").reshape(-1, 2)
    agent_start = 0
    for index, turn in enumerate(turns):
        start = round(turn["start_ms"] * RATE / 1000)
        end = round(turns[index + 1]["start_ms"] * RATE / 1000) if index + 1 < len(turns) else len(audio)
        heard = turn["playback"] = {}
        agent_end = end
        clipped = turn.get("gold", {}).get("interrupt", False)
        if clipped:
            agent_end, heard["interruption"] = interruption(audio, end)
        for side, expected, pcm in (
            ("caller", turn["ask"], audio[start:end, 0]),
            ("agent", turn["reply"], audio[agent_start:agent_end, 1]),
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
            if clipped and side == "agent":
                # Grade only the audible prefix. A complete old answer would fail interruption.
                count = len(words(heard[side]))
                if not 3 <= count < len(words(expected)):
                    raise AssertionError("Expected a partial first answer")
                expected = " ".join(words(expected)[:count])
                facts = words(expected)[:2]
            heard[side + "_score"] = compare(expected, heard[side], facts)
        agent_start = agent_end
    return round(len(audio) / RATE, 2)
