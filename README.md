# Trailhead Outfitters · Support

Local synthetic support demo. The customer portal and staff console share one login page. A background worker processes each question. The default offline mode uses approved answers. Optional drafting supports Gemini and OpenAI-compatible endpoints.

## What the launcher does

`app.demo` seeds only missing local accounts, launches the SQL queue worker and starts FastAPI. It preserves existing threads and passwords. The fixtures under evals/ are used only for tests. See [architecture, provider selection and tradeoffs](docs/choices.md).

| Directory | Responsibility |
|---|---|
| app/api | Authentication, customer conversations, staff review and voice endpoints |
| app/agent | Semantic intent classification, policy, orchestration and evidence checks |
| app/llm | Provider selection, common draft contract and API adapters |
| app/knowledge | Approved articles, local embeddings and optional pgvector indexing |
| app/speech | Local transcription, voice activity detection and synthesis |
| app/storage | Schema, transactions and account seeding |
| data and evals | Runtime fixtures and separate regression cases |

## Run in the prepared workspace

```sh
cd /Users/sohan/Documents/support
.venv/bin/python -m app.demo
```

The prepared workspace uses local Silero VAD, Whisper and Kokoro. Tap Finish to end a recording and check the transcript before sending. Use English for the demo. Hindi and Hinglish transcripts were unreliable in synthetic tests. See [voice setup](docs/setup.md) when installing from a clone.

Open [the local portal](http://127.0.0.1:8000). On first launch the terminal prints randomly generated passwords for the fictional customers and admin. Save them locally. Use two browser profiles or a private window for simultaneous sessions. Stop with Ctrl+C.

1. Sign in as **C01**. Select **New conversation** and ask “Is return shipping always free?” Check the conditions, $7.95 fee and article link.
2. Ask “Can you waive it for me?” The reply stays with staff.
3. In the second window, sign in as **admin**. Open the review, inspect its trace and write a reply and reason. Check the release box only if the agent should take future questions. Publish and check the customer window.
4. Open a new conversation and report “I was charged twice.” Confirm the priority handoff. Use fictional details only.

[Setup and voice installation](docs/setup.md) · [Specification](SPEC.md) · [Policy](docs/policy.md) · [Evaluation guide](docs/evaluations.md) · [Phase status](docs/plan.md) · [Changelog](changelog.md)

This is a loopback-only demo. Use synthetic data. The app does not process payments, perform commerce actions or place telephone calls.
