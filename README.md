# Trailhead Outfitters · Support

Local synthetic support demo. The customer portal and staff console share one login page. A background worker processes each question. The default offline mode uses approved answers. Optional drafting supports Gemini, LangChain and OpenAI-compatible endpoints.

[Run with Docker and monitoring](docs/deployment.md) · [Human review](docs/review.md) · [Evaluation gates](docs/evaluations.md)

## See the retrieval pipeline

[System walkthrough](SPEC.md) · [Hybrid retrieval design](docs/integration.md) · [Measured results](docs/benchmark.md)

One LangGraph worker handles text and voice. It selects approved policy articles, public manuals, authenticated store records or a staff handoff. Hybrid search combines BM25 and BGE over 758 synthetic sections. On 54 standard manual questions, dense retrieval ranked the right section first 34 times. Fusion reached 47 and reranking reached 54.

With the prepared local Qwen model, the agent answered **116 of 126** answerable manual questions and withheld **66 of 66** negative controls. The local model decides which approved text answers the question. Staff handle unsupported details. These are [synthetic results](docs/benchmark.md#local-manual-decisions-in-v8). Most cases have informed development. The final 20 fresh cases yielded nine correct answers, one missed answer and ten correct handoffs.

For a clean installation follow [setup](docs/setup.md), including the local BGE download. In the prepared workspace run `.venv/bin/python -m app.demo --showcase`. Sign in as Asha. Use a new conversation after each staff handoff.

1. Ask “Which cover fits PK-101 in a downpour?” Open the source link. In a second browser profile, sign in as admin and compare dense, lexical, fused and reranked results in the processing trace.
2. Ask “Where is my order TH-1001?” The store branch checks the account and uses zero model tokens.
3. In a new thread, ask “What size water bladder can I slip into my Alder 12 daypack?” Look for the 1 L reservoir in the answer.
4. Ask “Does the PK-101 hydration sleeve have insulation to keep water cold?” The manual lacks that detail. Staff can inspect the passages and handle the case.

To reproduce the table run `HF_HUB_OFFLINE=1 .venv/bin/python -m evals.benchmark`. Run `.venv/bin/python -m evals.manual_quality` to score the local selector separately. The offline showcase serves verified passages or approved fact sentences. Normal mode supports model-generated drafts with human review.

## Try a conversation

As Asha, ask “What are my recent orders?” Select “the jacket”. Press **Start call** once, allow the microphone and ask “Can I return it?” The reply should give the jacket deadline and conditions. In a new conversation try “Where is it?” The agent can use the last verified item without asking you to recap.

Try “How long is the return window? Who pays for return shipping?” Open the combined source. Mark an answer **Incomplete**, then select **Negative feedback** as staff to assess the issue. [Conversation tests](docs/evaluations.md#conversation-quality) check the answers and store records.

The browser shows interim recognition and sends one final question automatically after a pause. The prepared Mac uses Metal Whisper for English and Kokoro for playback. See [call timing and reproduction](docs/evaluations.md#measuring-time-to-first-audio). Speak during a reply to interrupt. **End call**, a hidden page, changing conversations or a handoff stops the microphone. There is no telephone number or outbound dialing.

## What the launcher does

`app.demo` seeds missing local accounts and orders, launches the SQL queue worker and starts FastAPI. It preserves existing threads and passwords. The fixtures under evals/ are used only for tests. See [architecture, provider selection and tradeoffs](docs/choices.md).

| Directory | Responsibility |
|---|---|
| app/api | Authentication, customer conversations, staff review and voice endpoints |
| app/agent | LangGraph, interrupts, policy, evidence checks and optional telemetry |
| app/commerce | Store connector, status lookups, eligibility and confirmed actions |
| app/llm | Provider selection, common draft contract and API adapters |
| app/knowledge | Manual ingestion, BM25, BGE, fusion, reranking and optional FAQ and manual pgvector indexes |
| app/speech | Local transcription, voice activity detection and synthesis |
| app/storage | Schema, transactions and account seeding |
| data and evals | Runtime fixtures and separate regression cases |

## Run in the prepared workspace

```sh
cd /Users/sohan/Documents/support
.venv/bin/python -m app.demo
```

For the customer picker, **use `.venv/bin/python -m app.demo --showcase` instead**. This uses a separate local database. Choose Asha and ask “Where is my order TH-1001?” Then open My orders & returns. See [the walkthrough and policy spec](docs/commerce.md) for partial refunds, staff approvals and all four profiles.

The prepared workspace uses local Silero VAD, Whisper and Kokoro. Use English for the demo. Hindi and Hinglish transcripts were unreliable in synthetic tests. See [voice setup](docs/setup.md) when installing from a clone.

Open [the local portal](http://127.0.0.1:8000). On first launch the terminal prints randomly generated passwords for the fictional customers and admin. Save them locally. Use two browser profiles or a private window for simultaneous sessions. Stop with Ctrl+C.

1. Sign in as **C01**. Select **New conversation** and ask “Is return shipping always free?” Check the conditions, $7.95 fee and article link.
2. Ask “Can you waive it for me?” The reply stays with staff.
3. In the second window, sign in as **admin**. Open the review, inspect its trace and write a reply and reason. Check the release box only if the agent should take future questions. Publish and check the customer window.
4. Open a new conversation and report “I was charged twice.” Confirm the priority handoff. Use fictional details only.

[Setup and voice installation](docs/setup.md) · [Specification](SPEC.md) · [Policy](docs/policy.md) · [Evaluation guide](docs/evaluations.md) · [Phase status](docs/plan.md) · [Changelog](changelog.md)

This is a loopback-only demo. Use synthetic data. Orders and return requests persist locally. Payments and shipping changes are simulated. **Start call** simulates a phone conversation entirely in the browser.
