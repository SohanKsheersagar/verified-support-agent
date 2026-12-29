"""Synthetic hands-free English regression using real recognition and order reads."""

import io
import os
import tempfile
import wave
from unittest.mock import patch

from app.api.threads import Turn, create, history, submit
from app.speech.voice import transcribe, shutdown
from app.storage.accounts import seed
from app.worker import process_one
from evals.ci import OFFLINE
from evals.voice import generate

# Spoken input, required customer decision and facts, separate from runtime examples.
CALLS = (
    (
        ("Where is my jacket?", "published", ("rain jacket", "delivered")),
        ("Can I return it?", "published", ("rain jacket", "unused with tags")),
        ("Thank you.", "published", ("welcome",)),
    ),
    (
        ("Where is my order T H one zero zero two?", "published", ("trekking poles",)),
        ("Where is my order T H one zero zero one?", "published", ("jacket", "daypack")),
    ),
    (("What is your return policy?", "published", ("Standard", "Plus", "Summit", "delivery")),),
    (("My credit card was stolen.", "escalate", ()),),
    (("I didn't authorize the payment.", "escalate", ()),),
    (("My phone won't charge.", "review", ()),),
)


def run():
    user = {"id": "C01"}
    passed = total = 0
    for i, call in enumerate(CALLS, 1):
        thread = create(user)["id"]
        for j, (spoken, state, facts) in enumerate(call, 1):
            clip = generate({"voice": "en-us", "spoken": spoken})
            with wave.open(io.BytesIO(clip)) as source:
                text = transcribe(source.readframes(source.getnframes()))
            submit(thread, Turn(message_id=str(j), channel="voice", text=text), user)
            if not process_one():
                raise RuntimeError("Missing worker claim")
            row = history(thread, user)[-1]
            ok = row["state"] == state and all(fact in row["reply"] for fact in facts)
            if state != "published":
                ok = ok and not row["reply"] and bool(row["ticket_id"])
            if not ok:
                print(f"Call {i}, turn {j}, expected {state}, received {row['state']}")
            total += 1
            passed += ok
    print(f"Spoken English outcomes {passed}/{total}")
    return int(passed != total)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder, patch.dict(
        os.environ,
        OFFLINE,
        VOICE_BACKEND="onnx",
        SILERO_ONNX_MODEL="models/silero_vad.onnx",
        DATABASE_URL="",
        SUPPORT_DB=folder + "/speech.db",
        AUTH_MODE="demo",
    ):
        seed()
        try:
            raise SystemExit(run())
        finally:
            shutdown()
