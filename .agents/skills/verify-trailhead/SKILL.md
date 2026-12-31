---
name: verify-trailhead
description: Verify Trailhead Outfitters support in Chrome after changes to the chat agent, retrieval, memory, tickets, ratings or voice. Run Playwright against the local app and save screenshots, decisions and replayable synthetic calls including interruption, accent and noise tests.
---

# Verify Trailhead

Use the [feature map](features/README.md) to choose the scope. Report the exact command, run directory, failures and limits. Keep evidence local and synthetic.

## Launch

From the repository root on the prepared Mac run

```sh
.agents/skills/verify-trailhead/scripts/verify all
```

For a new checkout follow [setup](../../../docs/setup.md) for Python 3.12, BGE, verified local Qwen with llama.cpp, Node, Silero, Whisper and Kokoro. Install Chrome, eSpeak NG, FFmpeg and Playwright for Python (`.venv/bin/python -m pip install playwright`). The helper defaults HF_HOME to .local/hf. Rebuild the English Metal worker with `sh app/speech/build_metal.sh` after the public-title context update. ONNX fallback has separate recognition behavior. The driver needs local process, loopback and headless browser access.

Each command creates a temporary SQLite database, initializes the schema and seeds synthetic accounts and orders. It starts the real app on its own bound 127.0.0.1 socket, a queue worker and a fresh Chrome profile. The driver signs in as C01 using a generated password in memory. Wait for **Doctor passed**. The command continues and cleans up on its own. Run one at a time to avoid resource contention. Never point it at a running customer session.

## Doctor

```sh
.agents/skills/verify-trailhead/scripts/verify doctor
```

This launches the full isolated profile and stops after read-only checks. Every drive repeats these checks inside its own instance. Require the worker heartbeat at /ready, /me matching C01, an empty authenticated /threads, the visible New conversation control and a served customer.js identical to this checkout. The runner records the Git revision and flags local edits. Restore missing local prerequisites if startup fails. No hosted fallback. A passing doctor alone gives no behavior coverage.

## Drive

```sh
.agents/skills/verify-trailhead/scripts/verify agent
.agents/skills/verify-trailhead/scripts/verify voice
.agents/skills/verify-trailhead/scripts/verify chat-stress
.agents/skills/verify-trailhead/scripts/verify acoustic
.agents/skills/verify-trailhead/scripts/verify stress
```

Use agent for text, including local manual reasoning without voice dependencies. Use voice for chat-to-call, tracking and escalation without Qwen. Use chat-stress for the seven difficult chats, acoustic for interruption and matched speech recordings, stress for both and all for the complete proof. See the [mode counts](features/README.md). The [driver](../../../evals/proof/portal.py) fills the login form, clicks #newThread and sends with #message and #send. The call uses #call and waits for #voiceStatus. Only the microphone input is synthetic. Keep the real endpoint detector, recognizer, worker, publication gate, speech generation and browser playback. Never inject messages, answers or decisions through internal events or database writes.

## Evidence

Open the printed proofs/&lt;UTC-run&gt;/index.html and review run.json. Require a successful exit, passed and cleaned flags, expected turn counts, and no browser errors or blocked external requests. Inspect action and result screenshots, recorded questions, expected facts, exclusions, citations, decision revisions, ticket priority and unchanged commerce state. Only the synthetic report contains diagnostic fields. The portal must keep staff material private.

For voice, **listen to the saved WAVs** in the HTML player. Check call.wav for the baseline, interruption.wav for the new question cutting off the old answer, and each accent in clean and noisy conditions. Check intelligibility, dates, interruptions or missing words, pauses and the silent handoff. The harness reopens the stereo WAV and runs local Whisper on both sides per turn. Read the transcriptions next to the published text. Report any perceptual defect even if the automated score passes. Distinguish machine transcription from human listening. No live microphone, speaker hardware, phone network, real account, hosted model or payment is exercised. Keep proofs out of Git, Docker and Graphify.

## Cleanup

The context manager stops its own worker, Uvicorn, Chrome and local model children and removes the temporary store on success or exception. Never kill by process name. The driver checks that the database directory is gone and Chrome is disconnected. It writes the report after teardown and checks its files. A failed run may contain partial evidence. Preserve it and use the new path printed by the next run.

## Helpers

`scripts/verify` is the one executable launcher. Run `.agents/skills/verify-trailhead/scripts/verify --help` for supported modes. From a completed run directory use `shasum -a 256 -c SHA256SUMS` to detect file changes. Checksums establish local file consistency only. Use `$pstack:maintain-verification-skill` when controls, policies, fixtures or workflows change.
