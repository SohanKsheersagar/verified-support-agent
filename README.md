# Trailhead Outfitters · Support

Local synthetic support demo. The customer portal and staff console share one login page. A background worker processes each question. The default offline mode uses approved answers. Optional drafting supports Gemini, LangChain and OpenAI-compatible endpoints.

[Run with Docker and monitoring](docs/deployment.md) · [Human review](docs/review.md) · [Evaluation gates](docs/evaluations.md)

## See the retrieval pipeline

[System walkthrough](SPEC.md) · [Hybrid retrieval design](docs/integration.md) · [Measured results](docs/benchmark.md)

The LangGraph worker chooses public manuals, approved FAQ evidence, authenticated store records or a human handoff. The synthetic knowledge base has 758 searchable sections. On 54 answerable templated test queries, dense search ranked the expected section first 34 times. Rank fusion reached 47. Entity expansion and reranking reached 54. The stricter publication gate automatically released two of those 54. It held all 64 separately authored manual questions for human review. See [independent results](docs/benchmark.md) and [operational decisions](docs/operations.md).

For a clean installation follow [setup](docs/setup.md), including the local BGE download. In the prepared workspace run `.venv/bin/python -m app.demo --showcase`. Sign in as Asha. Use a new conversation after each staff handoff.

1. Ask “Which cover fits PK-101 in a downpour?” Open the source link. In a second browser profile, sign in as admin and compare dense, lexical, fused and reranked results in the processing trace.
2. Ask “Where is my order TH-1001?” The store branch checks the account and uses zero model tokens.
3. Ask “How many litres can I fit in PK-114?” The capacity and reservoir sections are close. Staff can inspect both and ask which capacity the customer means. Publish a reply and inspect the resumed trace.

To reproduce the table run `HF_HUB_OFFLINE=1 .venv/bin/python -m evals.benchmark`. The offline showcase serves exact passages. Normal mode supports model-generated drafts with human review.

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

The prepared workspace uses local Silero VAD, Whisper and Kokoro. Tap Finish to end a recording and check the transcript before sending. Use English for the demo. Hindi and Hinglish transcripts were unreliable in synthetic tests. See [voice setup](docs/setup.md) when installing from a clone.

Open [the local portal](http://127.0.0.1:8000). On first launch the terminal prints randomly generated passwords for the fictional customers and admin. Save them locally. Use two browser profiles or a private window for simultaneous sessions. Stop with Ctrl+C.

1. Sign in as **C01**. Select **New conversation** and ask “Is return shipping always free?” Check the conditions, $7.95 fee and article link.
2. Ask “Can you waive it for me?” The reply stays with staff.
3. In the second window, sign in as **admin**. Open the review, inspect its trace and write a reply and reason. Check the release box only if the agent should take future questions. Publish and check the customer window.
4. Open a new conversation and report “I was charged twice.” Confirm the priority handoff. Use fictional details only.

[Setup and voice installation](docs/setup.md) · [Specification](SPEC.md) · [Policy](docs/policy.md) · [Evaluation guide](docs/evaluations.md) · [Phase status](docs/plan.md) · [Changelog](changelog.md)

This is a loopback-only demo. Use synthetic data. Orders and return requests persist locally. Payments, shipping changes and telephone calls are simulated or outside the demo.
