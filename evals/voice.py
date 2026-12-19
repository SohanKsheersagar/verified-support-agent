"""Generate synthetic WAVs locally or compare actual Whisper transcripts to the manifest."""

import argparse
import io
import subprocess
import wave

from app.settings import ROOT
from app.agent.engine import evaluate
from app.speech.voice import transcribe, wav
from evals.run import load


def generate(case):
    audio = subprocess.check_output(["espeak-ng", "-v", case["voice"], "--stdout", case["spoken"]])
    pcm = subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-i",
            "pipe:0",
            "-f",
            "s16le",
            "-ar",
            "16000",
            "-ac",
            "1",
            "pipe:1",
        ],
        input=audio,
        stdout=subprocess.PIPE,
        check=True,
    )
    return wav(pcm.stdout, 16000)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", action="store_true")
    options = parser.parse_args()
    folder = ROOT / "evals/audio"
    folder.mkdir(exist_ok=True)
    failures = 0
    exact = 0
    total = 0
    for case in load("evals/voice.csv"):
        path = folder / (case["id"] + ".wav")
        if options.generate:
            path.write_bytes(generate(case))
            continue
        with wave.open(io.BytesIO(path.read_bytes())) as audio:
            text = transcribe(
                audio.readframes(audio.getnframes()), "en" if case["language"] == "English" else "hi"
            )
        result = evaluate(dict(question=text, tier="standard", ownership=""))
        passed = result["state"] == case["route"]
        failures += not passed
        total += 1
        exact += text in {case["transcript"], case["spoken"]}
        print(
            case["id"],
            "route",
            result["state"],
            "expected",
            case["route"],
            text,
            "reference",
            case["transcript"],
        )
    if total:
        print(f"Exact transcripts {exact}/{total}, correct routes {total-failures}/{total}")
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
