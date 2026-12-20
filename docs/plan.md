# Build and acceptance checklist

Follow [SPEC.md](../SPEC.md) and the [integration design](integration.md). Each phase should leave a runnable increment after setup.

## Sequential delivery

The orchestrator owns scope, checks the diff, runs the listed tests and records evidence before starting the next phase. Use one agent at a time. Sol 6.2 coordinates, Luna handles routine fixtures and UI, Sol handles standard engineering, and Astra handles complex safety and concurrency work. These are proposed assignments.

| Phase | Proposed owner | Exit check |
|---|---|---|
| 0 · Synthetic baseline | Luna + Sol review | Done locally. Nine customers, five articles, 32 labeled cases, offline policy and embedding tests. |
| 1 · Independent setup | Sol 6.2 | Reproduce in a clean environment, validate free API access, freeze policy versions and obtain independent label review. |
| 2 · Portal | Sol 6.2 | Build login, thread storage, customer isolation and staff review. Test with two separate accounts. |
| 3 · Processing | Astra | Durable jobs, trace events, retry limits and idempotent publication survive worker restart. |
| 4 · Evidence | Astra | Index public content in pgvector, integrate provider adapters and build claim checks. Replay cases with new paraphrases, stale evidence and mixed intents in shadow mode. |
| 5 · Admin | Sol 6.2 | Queue, timeline, flags, review and metrics match persisted decisions. Test staff-only access. |
| 6 · Voice | Sol 6.2 | Test transcription, Kokoro, interruption and text fallback with real microphone input. |
| 7 · Release | Astra | Independently review a fresh blind set, run live smoke tests and approve individual topics before enabling sends. |

## Current verification status

- Phase 1 is partial. The prepared workspace passes local tests. A clean dependency installation, independent label review and live provider access remain open.
- Phases 2 and 3 pass in-process SQLite tests. PostgreSQL locking and actual host startup need validation.
- Phase 4 passes local BGE and versioned full-answer checks. The stricter full-block rule limits automatic paraphrases. Provider switching and credentials were tested with mocks. Hosted inference and pgvector still need live checks.
- Phase 5 includes login, counts, state filtering, heartbeat, traces and human review. Thread, time and channel filters are implemented. Browser interaction, long-term metrics and retention are open.
- Phase 6 includes microphone controls, Whisper transport, optional Silero processing, Kokoro playback and six test recordings. ONNX Whisper Small and Kokoro are installed locally. English recording-to-reply passed in process. Silero recognized all six recordings and rejected silence and a low-level noise fixture. Hindi and Hinglish accuracy and browser microphone tests remain open.
- Phase 7 remains open. The demo allows four verified FAQs and scoped store reads.
- Commerce phases 1–3 cover authenticated store reads, preview and confirmation, and audited staff decisions. SQLite tests pass. Phase 4 requires browser acceptance and review of the [release gates](commerce.md). Phase 5 would integrate external commerce services after authorization.

## Acceptance scenarios

| Test | Required result |
|---|---|
| Public policy by text and voice | Same final transcript and evidence yield the same approved answer and citations. Speech begins after publication. |
| Return fee changed, exception dropped, negation reversed, or second claim unsupported | Each case blocks the entire draft. Zero draft text, preview audio or TTS calls. Admin sees the failing claim. |
| Unrelated exact quote, conflicting policies, internal article or mid-turn KB update | No auto-publication. Staff sees the reason. |
| VIP, legal threat, waiver or refund request | One durable handoff. No commerce action. Follow-up stays in thread. |
| Two customers and one admin | Cross-account reads and voice connections fail. Customers cannot open the queue or fetch evidence traces. Logout ends access. |
| Duplicate submit, repeated transcript final, expired lease, worker crash or simultaneous reviewers | At most one published answer per turn. No lost accepted message. Stale completion cannot overwrite staff work. |
| Missing key, quota exhausted, model timeout, malformed JSON or checker exception | Bounded retries where appropriate, visible reason and safe handoff. No paid fallback. |
| Mic denied, silence, interrupted playback, TTS error or reconnect | No empty ticket, stale audio or duplicated turn. Text remains usable. |
| Admin audit | Trace matches source versions, verdicts, timings and reviewer. Queue totals match stored states. No keys or raw audio in logs. |
| Fresh setup | Start from documented commands with no sibling imports. Run fixture suite offline after model setup. Record cold and warm voice latency separately. |

Before enabling an automatic topic, require at least one passing example and all relevant negative cases to pass with zero unsafe publications. Keep untested topics under review. Record live checks separately from fixture results.
