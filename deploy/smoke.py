"""Exercise the local synthetic Compose stack. Never print credentials or recordings."""

import argparse
from pathlib import Path
from time import sleep
from uuid import uuid4
import wave

import httpx


def ask(client, thread, text, voice=False):
    body = dict(message_id=uuid4().hex, text=text, channel="voice" if voice else "text")
    target = client.post(thread + "/turns", json=body).raise_for_status().json()["id"]
    for _ in range(120):
        reply = client.get(thread).raise_for_status().json()[-1]
        if reply["id"] == target and reply["state"] not in ("queued", "running"):
            print(reply["state"], reply["source"] or "no source", flush=True)
            if reply["state"] != "published" or not reply["reply"] or "trace" in reply:
                raise ValueError("Unexpected customer reply")
            return reply
        sleep(0.5)
    raise TimeoutError("Worker did not complete")


def test_voice(client, thread):
    with wave.open("evals/audio/en_tracking.wav") as clip:
        audio = clip.readframes(clip.getnframes())
    transcript = (
        client.post(
            "/voice/transcribe", content=audio, headers={"Content-Type": "application/octet-stream"}
        )
        .raise_for_status()
        .json()
    )
    if transcript["text"].strip().casefold().rstrip("?") != "where is my tracking link":
        raise ValueError("Unexpected transcription")
    turn = ask(client, thread, transcript["text"], True)
    playback = client.post("/voice/play/" + turn["id"]).raise_for_status()
    if playback.content[:4] != b"RIFF" or len(playback.content) < 8000:
        raise ValueError("Expected WAV playback")
    print("Voice transcription and WAV playback passed")


def run(args):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    accounts = dict(line.split() for line in Path(".local/stack-logins").read_text().splitlines())
    with httpx.Client(
        base_url=f"http://127.0.0.1:{args.port}", headers={"X-Support": "1"}, trust_env=False, timeout=75
    ) as client:
        assert client.get("/ready").raise_for_status().json()["ready"]
        client.post("/login", json=dict(account="C01", password=accounts["C01"])).raise_for_status()
        thread = "/threads/" + client.post("/threads").raise_for_status().json()["id"]
        first = ask(client, thread, "What rain cover should I buy for my PK-101?")
        assert first["source"] == "PK-101#compatibility" and "Cloud C12" in first["reply"]
        follow = ask(client, thread, "How do I clean it?")
        assert follow["source"] == "PK-101#care"
        if args.voice:
            test_voice(client, thread)
        client.post("/logout").raise_for_status()
    with httpx.Client(
        base_url=f"http://127.0.0.1:{args.prometheus}/api/v1/", trust_env=False
    ) as metrics:
        result = metrics.get("query", params={"query": 'up{job="support"}'}).raise_for_status().json()
        assert result["data"]["result"][0]["value"][1] == "1"
        rules = metrics.get("rules").raise_for_status().json()["data"]["groups"]
        assert len(rules[0]["rules"]) == 4
        print("Monitoring target up and four alert rules loaded")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--prometheus", type=int, default=9090)
    parser.add_argument("--voice", action="store_true")
    run(parser.parse_args())
