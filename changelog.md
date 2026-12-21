# Changelog

## 2026-12-19 · Design draft

- Inspected support-agent, cxFirst and id8nxt/grounded-or-not. Mapped reusable source files and gaps in [integration design](docs/integration.md).
- Added the [product spec](SPEC.md), [implementation checklist](docs/plan.md) and [agent workflow](AGENTS.md).
- Checked Google’s published model pricing. Account access, dependency compatibility, microphone behavior and end-to-end performance remain untested.
- No application code, credentials or databases migrated. Graphify has no project configuration yet. Implementation awaits spec review.

## 2026-12-19 · Fresh offline baseline

- Switched to a from-scratch implementation with sequential verification. Added [policy](docs/policy.md), [evaluation workflow](docs/evaluations.md), five fictional articles, nine customers, 32 labeled questions, a deterministic router and local vector search.
- Added blank local credentials and a tracked template. No provider requests, real data or subagents used.
- Four unit tests passed. Routing matched 32/32 cases and the expected article ranked first on 15/15 labeled retrieval queries. Used the existing support-agent Python interpreter for installed libraries only. Default Python had incompatible tokenizers and network access prevented an independent package install. Fresh installation and live behavior remain unverified.
- Enabled Graphify and verified the initial graph snapshot with 68 nodes, 88 edges and 0 hyperedges.

## 2026-12-19 · Local portal and worker

- Built login, isolated customer conversations, durable queue leasing, staff review and explicit release from scratch. Added a staff dashboard with counts, filters, heartbeat, decision traces, p50/p95 and review reasons.
- Enabled four approved automatic FAQ replies in the prepared local demo. Added version checks, optional Gemini drafting, local BGE retrieval, PostgreSQL index support and SQLite for standalone testing. No real customer data or keys were needed.
- Added tap-to-record, bounded local Whisper.cpp transcription, optional Silero VAD, published-only Kokoro playback and six synthetic English, Hindi and Hinglish WAVs. Tested their format and reference routing. Full speech recognition and playback still need weights and a microphone run.
- Sol 6.2 handled setup and UI. Astra 6.2 handled the queue and independent review. Resolved plaintext one-time code handling, worker database retry, graceful shutdown and explicit staff release. The orchestrator verified each integration.
- 22 tests passed. All 32 synthetic policy decisions matched and BGE ranked the labeled source first on 15/15 queries. A separate worker processed an approved reply and waiver request through the in-process HTTP client, followed by a staff reply. Clean worker exit verified. All five browser modules passed syntax checks.
- Network restrictions prevented package and model downloads. Local ports, Chromium startup and PostgreSQL shared memory were blocked. The prepared environment inherits system packages and uses a compatible locally installed tokenizer. Live Gemini, PostgreSQL, browser and actual voice remain unverified. See [setup](docs/setup.md) and [remaining checks](docs/plan.md).

## 2026-12-19 · Offline speech installation and Git preparation

- Installed locally cached multilingual Whisper Small and Kokoro-82M ONNX weights and pinned the Node dependencies. The prepared .env selects ONNX. Added a language selector and experimental input warning.
- Tested a synthetic English voice turn through the authenticated API, local BGE, worker and Kokoro playback. TRACK-1 was verified and published. All 22 unit tests and 32 text routing cases passed. BGE ranked the expected article first in 15/15 labeled queries.
- The six-recording evaluation failed. Two English transcripts were exact. Four routes matched. The Hindi and Hinglish duplicate-charge reports reached ordinary review instead of escalation. Microphone input, Silero and live Gemini remain unverified.
- Network restrictions blocked new downloads, Gemini and GitHub. Prepared separate local Git metadata under .local/history because the workspace prohibits writing .git. Excluded credentials, dependencies, databases, model weights and local artifacts from the snapshot.

## 2026-12-19 · Silero verification

- Loaded the downloaded ONNX file and enabled Silero in the local configuration. It checks completed recordings before Whisper. No voice activity causes a 422 response. A missing configured detector leaves text usable. The microphone still stops manually or at the time limit.
- 25 automated tests, 32 routing examples and 15 top-ranked retrieval cases passed. Real Silero detected all six synthetic recordings and rejected silence and low-level synthetic noise.
- An authenticated API test with SQLite and a separate worker published the verified English tracking reply, produced 4.925 seconds of Kokoro speech and escalated a spoken duplicate charge. The staff reply reached the customer.
- The voice evaluation still failed with 2/6 exact transcripts and 4/6 correct routes. The two non-English duplicate-charge clips went to review. Chromium and local server binding remain restricted, as do Gemini and GitHub connections. No live customer data used.

## 2026-12-19 · Modular workflow and semantic routing

- Organized the Python application into API, agent, knowledge, LLM, speech and storage packages. Preserved the demo and worker entry points. Added [architecture choices](docs/choices.md) and updated AGENTS.md with the reuse check, 200-line target and 300-line ceiling.
- Replaced keyword-based support routing with local BGE comparisons against full intent examples. Kept secret redaction separate. Full-question matches to approved FAQ versions remain mandatory for automatic answers. Missing semantic inference sends unmatched requests to staff.
- Added offline, Gemini and OpenAI-compatible provider selection. Kept the local profile offline. Provider tests used mock HTTP responses and checked key isolation, configuration errors and rejected evidence.
- Verified 31 tests, 32/32 synthetic text decisions and 15/15 labeled retrieval rankings. The in-process portal and separate worker completed recorded speech, staff escalation and reply. Repeated demo seeding preserved credentials and created no conversations. The largest handwritten file had 175 lines.
- Speech results were 2/6 exact transcripts and 5/6 expected routes. A misheard Hindi refund went to urgent review. Thresholds are provisional and the test examples were visible during development. No live LLM, browser or PostgreSQL verification.

## 2026-12-19 · Drafting gateway and prompt size

- Added optional LangChain chat model initialization behind the existing gateway. Kept native Gemini, OpenAI-compatible and offline modes. Added separate provider input usage when reported.
- Sent only the selected source, its full answer, version and one question. The four existing FAQ prompt bodies dropped from 1,329 to 461 tokens with o200k_base and local top-three retrieval. Excludes provider envelopes and output. Six provider tests passed. Initialized a real LangChain OpenAI client with mocked invocation. No hosted requests.

## 2026-12-19 · Authenticated commerce and validation

- Added synthetic order, shipment and refund reads with owner checks, live policy previews, explicit confirmation, staff decisions and audit events. Added the isolated showcase switch.
- Bound prompts to one approved FAQ, validated model JSON, rechecked facts before publication and separated staff traces from public replies.
- The baseline suite and ten focused commerce/provider tests passed locally on SQLite. Real payment and carrier connections remain outside this demo.

## 2026-12-19 · Portal workflows

- Added the showcase customer picker, My orders, fee preview and confirmation, and the staff request panel. All portal modules passed Node syntax checks. All 38 Python tests and 32 offline text cases passed. Interactive browser testing remains outstanding.

## 2026-12-19 · Review and monitoring

- Preserved exception fees, added inspection and refund declines, held failed refunds for review and limited non-audio request sizes. Added staff counters for open requests, store lookups, malformed drafts and reported input tokens.
- Passed 40 tests with local models and syntax checks for each portal module. The counters cover stored decisions and cannot reconstruct every retry.

## 2026-12-19 · Commerce specification

- Recorded the proposed tier windows, customer and staff walkthroughs, policy and confirmation rules, adapter choices, prompt estimate and production release gates. Refreshed the local Graphify index and checked repository links.

## 2026-12-20 · Knowledge and relevance labels

- Generated 250 products, eight guides, two exclusion controls and 116 retrieval questions. Both corpus tests passed. Shared templates limit external validity.

## 2026-12-20 · Hybrid retrieval

- Added digest-approved section ingestion, local BGE vectors, lexical BM25, reciprocal rank fusion, entity-aware reranking and abstention. Three focused tests passed. The local vector cache is per worker.

## 2026-12-20 · LangGraph orchestration and human review

- Replaced procedural orchestration with a StateGraph, scoped evidence branches, conditional verification, and interrupt snapshots saved with SQL decisions. Staff resume with an authenticated revision check. Added source links, mixed-request safeguards, retrieval counters and optional OTLP spans.
- Passed 50 tests, all 32 text routing examples and portal module syntax checks. Live provider calls, remote telemetry, browser microphone, PostgreSQL and concurrent load remain unverified.

## 2026-12-20 · Retrieval evaluation

- Compared lexical, dense, fused and reranked candidates and LangGraph decisions over 116 generated questions. Reproduced 53 correct accepts on 54 answerable test cases and four withheld negatives. Templates overlap across splits. See [benchmark](docs/benchmark.md).

## 2026-12-20 · System specification

- Rewrote the product spec, retrieval contracts and phase gates. Updated setup, routing, commerce, model choices, evaluation guide, repository instructions and demo walkthrough. Linked evidence and identified remaining release checks.

## 2026-12-20 · Independent synthetic challenges and neural comparison

- Froze 40 separately authored questions before scoring. Ran CPU MiniLM and feature reranking on identical candidates. MiniLM improved challenge top-one by one result and lost three on templated test cases. Keep neural ranking in evaluation. No change to publication authority.

## 2026-12-20 · Question coverage, context and claim checks

- The initial graph returned seven irrelevant answers on 16 hard negatives. Added bounded public topics, separate local span-versus-no-answer scoring, narrow whole-question approvals and staff review for uncertain coverage. The revised run held all 16 and sent four of 24 positives. The challenge set influenced the threshold and is now development evidence.
- Cached approved FAQ vectors by text and encoder revision. Added shadow NLI and numeric diagnostics. The 30-claim benchmark exposed two false supports after quantity checks. The diagnostic cannot grant publication.

## 2026-12-20 · Deployment exercises

- Verified real OTLP delivery to an isolated local Langfuse instance by trace ID. Confirmed the probe, worker, routing, FAQ, draft and verify spans through the v2 observations API. Removed the test deployment afterward.
- Added signed external bearer authentication, issuer-bound account mapping, startup configuration checks and worker readiness. Tested with ephemeral RSA keys and stubbed discovery. A live identity provider remains untested.
- Exercised four workers against SQLite and temporary PostgreSQL with pgvector. Each backend published 80 unique replies once and discarded two stale completions in recovery. A missing vector caused the PostgreSQL lookup to fail closed.

## 2026-12-20 · Audit and release boundary

- A separate 24-question synthetic audit exposed three incorrect reader suggestions out of four. Removed reader authority and added a regression test. Hold noncanonical manual questions for staff with the top three current sections. All 64 independent cases now go to staff, including 36 answerable cases.
- Updated the spec, setup, benchmark and operations guide. Passed 61 Python tests, the 32 policy fixtures, and portal syntax checks. Broad manual automation remains blocked pending better coverage checks and fresh blind review.

## 2026-12-20 · Bounded turn memory and live drafting

- Added same-thread product and order follow-ups from the immediately preceding verified turn, bounded to 30 minutes and revalidated at publication. Nine graph and memory integration tests passed locally.
- Ran two consented public synthetic examples with gemini-3.5-flash-lite on the project reported as billing disabled. RET-1 verified at 1,072 ms and 148/286 prompt/total tokens. PK-101 compatibility produced a paraphrase held for review at 1,145 ms and 187/368 tokens. No live customer data, billing lookup or persistent provider change.

## 2026-12-20 · Coverage, reviewed labels and continuous evaluation

- Extended full-question eligibility by product family, attribute, explicit SKU or full name. Both owner-reviewed examples replayed correctly. Added version-bound synthetic review intake and a separate offline release gate for decision safety and retrieval regressions.
- GitHub Actions runs CPU-only tests, routing and manual checks, UI syntax and Compose validation. No provider credentials are required.

## 2026-12-20 · Isolated runtime and CI

- Added a non-root CPU image, Compose services for PostgreSQL, initialization, API, worker and aggregate monitoring, Prometheus storage and alert rules. Verified the private metrics boundary and brought up the text stack.
- Added the GitHub Actions workflow with offline safety and retrieval gates, CPU dependencies, model caching, UI syntax checks and Compose validation.

## 2026-12-20 · Voice deployment and release verification

- Added an optional local speech image and a synthetic HTTP smoke test. Confirmed the Cloud C12 reply, same-thread care follow-up, English WAV transcription, published tracking answer, playback, Prometheus scrape and four loaded rules. No physical microphone test.
- All 72 local tests and [the initial hosted workflow](https://github.com/SohanKsheersagar/verified-support-agent/actions/runs/50623943605) passed. The rerun sent two of 54 templated positives and held all 64 challenge and audit cases. Updated benchmark timings and documented the gap between retrieval and release.

## 2026-12-21 · Investigation tickets

- Added a durable SUP reference for new review and escalation decisions, grouped until staff release. Staff see the customer's account, request history, evidence, current matching order and refund records, and suggested next step. Customer responses expose only the reference.
- Verified the SQLite ticket lifecycle, priority upgrade, access checks and guarded release alongside portal and worker tests. Existing held messages retain the previous review workflow. Tickets stay in the local database.

## 2026-12-21 · Multi-turn delivery investigation

- Added local semantic delivery classification, scoped item resolution, separate missing and damage reports, bounded follow-ups across interruptions, shipment facts and a staff-only return preview. Blocked early typing during new thread creation after reproducing a lost message in Chrome.
- 82 local tests passed with the Docker encoder copied to the ignored cache (HF_HOME=$PWD/.local/hf). Offline evaluation gates passed. Verified the four-message customer journey and staff evidence in Chrome on Docker PostgreSQL, then tested recorded English voice, manual follow-up and monitoring. No live model calls.
- Limited to English delivery examples, a single order and one item per issue. No automated financial or fulfillment actions. See SPEC section 9.

## 2026-12-21 · Policy v5 and bounded investigation planning

- Added typed LangGraph read plans, per-call evidence and timing, scoped item and order selection, interrupted follow-ups and full-result revalidation. Failed refund status can add shipment and policy checks. Staff retain action authority.
- Passed 98 offline tests, JavaScript syntax checks and the evaluation gates. The first evaluation run identified missing empty fields for held results. Restored the common result shape and covered the no-session case. Automated manual sends remain 2/54 on the templated positives.
- English synthetic cases cover at most six reads, with a 400-character planner budget. No live merchant writes or hosted model usage.

## 2026-12-21 · Planner handoff and Docker checks

- Staff ticket timelines now show each saved lookup, its record IDs and policy wording. Flag requested actions for review. Documented the investigation path and limits.
- Verified a combined order and return question, a product interruption, item selection and a replacement ticket through headless Chrome against Docker PostgreSQL. Reran voice transcription, playback, manual follow-up and Prometheus checks. Test cases remain open locally. No physical microphone or live fulfillment test.
