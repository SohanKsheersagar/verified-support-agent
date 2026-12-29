# Sequential implementation and release checks

Each stage owns a testable handoff. The coordinator reviews files and reruns checks before relying on a stage. The [specification](../SPEC.md) defines the product contract.

| Phase | Implementation and handoff | Evidence or remaining gate |
|---|---|---|
| 0 · Existing service | Authenticated text and voice turns, SQL worker, synthetic store, policy and staff console | Local SQLite baseline and [commerce walkthrough](commerce.md) |
| 1 · Corpus | Generate 250 variants and guides. Separate public manuals, excluded documents and relevance labels. | [Reproduction and split tests](../tests/test_corpus.py) passed |
| 2 · Retrieval | Approve and split documents, index BM25 and BGE, fuse, expand identities, rerank and abstain. | [Hybrid tests](../tests/test_hybrid.py) passed including altered source and unknown products |
| 3 · Orchestration | Route with LangGraph, generate a bounded draft, verify evidence, interrupt, persist and resume. | [Graph tests](../tests/test_graph.py) passed including owner-scoped HTTP flows, stale evidence and one draft across resume |
| 4 · Evaluation | Compare each retrieval stage and actual graph decisions. Track false accepts and refusals independently. | [180 synthetic queries](benchmark.md), [neural ranking](neural.md), [NLI](grounding.md) and 32 policy examples exercised offline |
| 5 · Operations | Surface candidate scores, stage timing and search counts. Add optional OTLP adapter. | [Self-hosted Langfuse delivery](operations.md) verified. Alert delivery and retention controls remain open |
| 6 · Independent qualification | Freeze the corpus and thresholds. Collect separately authored difficult cases, misspellings, mixed risks, multiple languages and out-of-scope requests. | Two separate synthetic sets exposed reader failures. Require human adjudication and fresh blind questions. Measure helpfulness separately. |
| 7 · Deployment | Run real infrastructure and privacy tests below. Start in staff-only shadow mode. | [SQLite and PostgreSQL load and recovery](load.md) exercised. Signed bearer tests passed. Live issuer, infrastructure and privacy controls remain open. |

## Release checklist

- Verify clean installation and pinned model download. Confirm the chosen provider's quota and billing settings before live calls.
- Exercise the browser picker, login, sign-out, accessibility, microphone denial, automatic endpoint detection, playback interruption and private-window staff flow. Recheck Hindi and Hinglish urgency with native speakers.
- Replace demonstration identities with authenticated production principals. Test role restrictions, session expiry, rate limits, sensitive-data redaction, trace retention and audit access. Remove demo provisioning.
- Load-test PostgreSQL claims, lease expiry, worker restarts, concurrent reviewers and duplicate customer confirmations. Test upgrade and rollback with outstanding interrupts. Restore a backup and reconcile affected cases.
- Run connector contract tests against a merchant sandbox. Check scoped reads, stale versions, request replay, remote reconciliation and settlement failures. Require financial authorization independently of generated text.
- Measure cold start, warm retrieval, end-to-end p95, queue age, provider input/output usage, false accepts, missed escalations and review backlog. Verify alerts with a stopped worker and a failed exporter.
- Disable AUTO_MANUALS to hold manual responses. Disable AUTO_REPLY to hold other substantive automated answers. Restart workers and verify the effective environment. The isolated showcase intentionally overrides these switches.

For any unsafe output, disable the affected route, preserve a redacted reproduction, identify whether retrieval, ranking, routing, generation or publication failed, add a test, then repeat the release checks before reenabling it.

## Delivery and ticket increment

[Delivery investigations](../SPEC.md#9-delivery-investigations-and-human-handoff) passed the SQLite conversation and ticket tests and a Docker PostgreSQL customer-to-staff walkthrough. Remaining work includes independent multi-turn labels, multi-order incidents, case assignment and SLA delivery.

## Investigation planner increment

Verified the [multi-tool workflow](../SPEC.md#10-planning-investigations-across-tools) in Docker with a synthetic customer and staff user. The customer asked about tracking and returns, interrupted with a rain-cover question, selected a jacket and requested replacement. The staff view showed shipment evidence and RET-v1. Independent multilingual planner evaluation and connector failure drills remain open.

## Conversation quality goal · 29 December 2026

A signed-in customer should be able to move between chat and voice, resolve supported questions with current evidence, revisit a past topic and reach staff for exceptions. Evaluate correctness and completion separately. Keep the following gates in sequence.

1. Verified 29 synthetic conversations across 66 turns in isolated stores. The [continuity tests](../tests/test_continuity.py) exercise overnight handoffs, disputes, changing records and customer isolation. Real customer conversations still need staff adjudication.
2. [Local manual evaluation](benchmark.md#local-manual-decisions-in-v8) passed the synthetic coverage targets with zero incorrect sends. The worker replay verified two additional journeys covering product follow-ups and mixed actions. Obtain independent human judgments before expanding beyond the local demo. The [return policy tests](../tests/test_policy_bundle.py) verify full-source checks and stale or missing evidence.
3. Staff can assess a negative rating once per revision. Reproduce disputed replies using synthetic data, review expected outcomes before tuning and rerun the [scorecard](evaluations.md#conversation-quality). Measure resolution and repeat contact on consented data.
4. The [browser test](../evals/browser_call.py) exercises hands-free speech, a typed order followed by a spoken return request, interruption, handoff and microphone shutdown. Validate with real devices, background noise and native speakers. Interim recognition uses growing snapshots. Verify long-utterance bandwidth and tail latency on real devices. Only final text enters the agent. The browser call is the intended phone simulation. Telephone network integration is out of scope. A merchant sandbox, a production issuer and deployment privacy controls remain open.
