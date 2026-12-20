# Unified support agent

19 December 2026 · Local demo implemented · [Run it](README.md)

**Recommendation** — Build one FastAPI application in `support/` from scratch with a fictional outdoor store. A customer can type, speak, switch channels mid-conversation, and return to the same ticket. An administrator can see how each answer was produced and take over when evidence is incomplete.

Start with the [routing policy](docs/policy.md) and [evaluation workflow](docs/evaluations.md). Read the [integration design](docs/integration.md) for source files, contracts and failure handling. The [build checklist](docs/plan.md) defines the order and acceptance tests. Edit this file first when changing scope.

## Commerce release

Read the [store specification, policy, sample orders and release gates](docs/commerce.md). The local worker can check shipment status, refund status and return eligibility against the signed-in customer’s records. For writes the customer opens My orders, previews the terms and confirms. Only an eligible return can open without staff review. Staff inspect returns, approve simulated refunds and resolve exceptions. The model cannot execute transactions.

Customer wording should identify the item, explain the result and give one useful next step. Preserve exact amounts and dates. Keep internal policy text, prompts and draft decisions in staff views. The proposed membership windows are 30, 45 and 60 days from delivery for Standard, Plus and Summit.

## What the first demo should prove

1. A signed-in customer asks “Is return shipping always free?” by microphone.
2. The browser displays the final transcript. The server retrieves the public returns article. The offline worker uses the approved answer. Optional model drafting must match the evidence.
3. The answer must preserve the exceptions for defective, damaged or incorrect items and the $7.95 fee otherwise. The system checks each claim against the current article. Only a passing answer appears in chat and plays through Kokoro. The customer can open the source.
4. The customer types “Can you waive it for me?” in the same thread. The agent cannot grant a waiver. It records a handoff and shows the ticket reference.
5. An admin signs in, locates the thread, sees timings, sources and the handoff reason, and replies. The customer sees that reply once, labeled as human.
6. Replay step 2 with a draft claiming all returns are free. The admin can inspect the rejected claim. No part of that draft reaches the customer, including audio.

## Decisions to review

| Question | Proposed first release | Consequence |
|---|---|---|
| What counts as a call? | English, Hindi and Hinglish browser input tests with tap to speak, transcript, stop playback and text fallback | Real phone numbers and inbound telephone routing require a separate integration. |
| Which drafting provider? | Offline by default. [Gemini, LangChain or OpenAI-compatible](docs/choices.md) adapters are optional. Use local Whisper Small via ONNX, with whisper.cpp available as an alternative. | No transcription API key. Kokoro output remains English. |
| What may be published automatically? | Four verified public FAQs and scoped store reads in the demo | Ambiguity prompts clarification or review. Failed refunds go to staff. |
| Which business data? | Fresh synthetic customers, tickets and policies | Keep CX First’s separate store, currency, customers and simulated actions out of this dataset. |
| Who operates it? | Implement a staff role for the admin console | One organization, no self-service staff signup. Customers can read only their own threads. |
| Where does it run? | Local SQLite demo with optional PostgreSQL and pgvector | Local embeddings and Kokoro need model downloads, memory and CPU. Benchmark on the target machine. |

## Product requirements

- **Conversation** — Login, create or reopen a thread, see history and pending status, send one turn at a time, and recover after refresh. A voice transcript becomes one ordinary message. Ignore partial transcripts for answering.
- **Knowledge** — Retrieve versioned public passages. Conversation history can resolve references but cannot establish facts. Show article titles and source links beside verified answers. Preserve eligibility, exclusions, units and timing. Ask a specific clarifying question when a required detail is missing.
- **Verification** — Check the complete answer before display or synthesis. Missing support for even one claim blocks the whole answer. A match establishes textual support only. It cannot establish relevance, policy precedence or account eligibility by itself.
- **Handoff** — Route legal, VIP, disputed, unsupported and action requests to a durable staff queue. Acknowledge only a saved handoff. No automatic refunds, replacements, account changes or other side effects. Staff own the thread until they close or release it.
- **Admin** — Show waiting, running, failed, completed and review counts, oldest wait and worker heartbeat. Filter by time, status, channel and thread. Open a timeline with stage durations, model, retrieved sources, claim verdicts, errors, retries and final disposition. Show p50/p95 latency, verification pass rate and handoff rate with sample counts. Distinguish operational retries from human decisions.
- **Voice** — Indicate listening, processing and speaking. Stop cancels capture or playback immediately. A denied microphone or speech failure leaves text usable. A new turn stops old audio. Do not automatically play historical messages.
- **Free API use** — Use a dedicated project with billing disabled and verify free access for the drafting model before live testing. Set request limits and timeouts. No automatic paid fallback. Without credentials use fixtures explicitly labeled as demo data, or offer staff help in live mode.

Google lists free standard usage for [3.5 Flash-Lite](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.5-flash-lite). Free-tier content may be used for product improvement. Quotas vary by project. Use synthetic conversations and test audio only. Review [data terms](https://ai.google.dev/gemini-api/terms) and consent before any real customer pilot.

## Configuration

The local `.env` is ignored. See `.env.example` for the template. Load configuration once on the server and worker. Paste the dedicated key locally only. Never import keys from sibling projects.

```dotenv
GEMINI_API_KEY=
LLM_PROVIDER=offline
LLM_MODEL=
LLM_BASE_URL=
LLM_API_KEY=
VOICE_BACKEND=onnx
SILERO_ONNX_MODEL=models/silero_vad.onnx
WHISPER_CPP_BIN=whisper-cli
WHISPER_CPP_MODEL=models/ggml-small.bin
KOKORO_VOICE=af_heart
DATABASE_URL=
EMBEDDING_MODEL=BAAI/bge-small-en-v1.5
EMBEDDING_REVISION=5c38ec7c405ec4b44b94cc5a9bb96e735b38267a
AUTO_REPLY=true
USE_EMBEDDINGS=true
```

The offline baseline pins the same model in code. See the evaluation guide for embedding details. Provide setup commands for database migration, test accounts, model downloads, indexing and launch with the first working build.

## Release boundary

The first release is a local, synthetic-data demo. A production rollout, phone service, autonomous commerce tools, playbook editing and optional semantic verification remain separate decisions. Success requires the [acceptance scenarios](docs/plan.md) to pass, including a live provider and microphone check. No live result is implied by this design.
