# Integration design

Target architecture for [the product spec](../SPEC.md). Findings below come from source inspection. Compatibility and runtime performance still need tests.

## Fresh implementation

Write new modules in support. Use the sibling projects only to understand requirements. No copied source, shared database, environment files or runtime dependency on their applications.

- support-agent illustrates authenticated threads, vector search and review. Build fresh tables, public-only retrieval and one shared publication decision.
- cxFirst illustrates microphone capture and Kokoro playback. Use local Whisper.cpp for recognition. Do not synthesize speculative text.
- id8nxt illustrates checking claims against policy passages. Start with exact approved blocks. Build a separate claim checker for drafts, including conflicting terms, numbers, negations and omitted conditions.

The [offline baseline](evaluations.md) is the first executable slice. Everything below describes the target application. Use the [routing policy](policy.md) for precedence. A matching approved FAQ can bypass generation. All generated drafts require verification.

## Runtime

For the implemented commerce API, state transitions and connector boundaries see [commerce](commerce.md). The store path bypasses FAQ retrieval and model generation.

See [implemented architecture](choices.md) for the current Python workflow and provider interfaces. The diagram includes planned deployment components.

```text
Customer browser                   Staff browser
 text | mic | playback              queue | trace | review
       |                                     |
       +-------- FastAPI + session auth -----+
                   |                 |
          Whisper.cpp locally       |  PostgreSQL + pgvector
                   |                 |  threads, turns, jobs, events, KB
             final transcript ------>|
                                     |
                               Python worker
                   triage -> retrieval -> optional draft
                                     |
                         citation + claim checks
                                     |
                     publish or request staff review
                                     |
                 approved text -> optional local Kokoro
```

Keep capture, transcription and playback interactive. Queue finalized turns only. Poll for persisted state initially. Use bounded HTTP uploads for completed speech. The browser confirms the transcript before submission. Run bounded Kokoro work off the web event loop. One database supports both the job queue and human review, with separate states for each.

## Proposed interfaces

| Operation | Contract |
|---|---|
| POST /threads | Authenticated customer creates an owned thread. |
| POST /threads/{id}/turns | Accept text and client-generated message ID. Return 202 with turn ID and state. Replays return the existing turn. |
| POST /voice/transcribe and /voice/play/{turn_id} | Accept bounded mono 16 kHz PCM and return editable text. Synthesize only owned published replies. |
| GET /threads/{id} | Owned history, pending state and published replies with public source links. Never serialize draft fields. |
| GET /admin/queue and /admin/turns/{id} | Staff-only filtered queue, aggregates and trace detail. |
| POST /admin/turns/{id}/review | Staff submits reply and optional release with expected revision. Record actor and reason. Reject stale decisions with 409. |

Build a session-based login/logout flow. Validate role and resource access on every read, write and socket reconnect. Protect state changes against cross-site requests. Limit text length, audio duration, frame size and attempts per account. Cancel audio on logout or expired session.

## Durable processing

- Link each thread to its authenticated customer. Add a turn identifier, channel, client message ID, state, timestamps and trace ID. Enforce unique (thread, client message ID). Reject reuse with changed content. Serialize active turns per thread.
- Commit the customer message and job together. A worker leases one due job with `FOR UPDATE SKIP LOCKED`, commits, then performs inference outside the transaction. Record attempt, lease token, expiry and next eligible time. Reclaim expired leases. Discard stale worker results.
- Move from queued to running to published or needs_review. Retry transient failures at most twice with backoff. Respect provider retry hints. Exhausted quota, invalid output or failed verification goes directly to review. Surface failed infrastructure jobs with a staff retry action.
- Atomically persist the verdict, unique final reply or review request, event and job completion. Recheck ownership, thread revision and article versions inside that transaction. A crash may repeat inference but must never duplicate a reply. While staff own a thread, append follow-ups to that queue.
- Deliver audio only for the current committed message ID. Ignore late chunks after interruption. TTS failure leaves the published answer intact. If storage fails, show a retryable error without claiming a ticket exists.

## Publication rules

1. Run deterministic escalation rules first. Use templates for system status and clarifications. Route requests that require business actions to staff.
2. Retrieve the top three current public passages using the pinned embedding configuration. Keep headings, scope and exclusions. Treat all input as data. Send minimal synthetic context to the configured adapter.
3. Require a structured result containing answerable, draft and citations with source ID, version and exact quote. Reject missing fields, unknown articles, stale versions or quotes absent from source text.
4. Run the new checker against full relevant passages with preserved boundaries. Map every supported claim back to its cited passage. Inspect conflicts across retrieved passages. Require nonempty claims, complete question coverage and no unsupported, contradictory or unscoped claims. If coverage cannot be established, hold for review.
5. For initial automatic topics, restrict replies to reviewed complete answer blocks selected from versioned public content. Compare the draft to the approved block including conditions. A checker pass alone cannot enable new wording. Other drafts require staff review. Recheck staff edits and show warnings. Require an explicit recorded human decision for exceptions.
6. Publish only the accepted text. Keep citations separate from speech. Test spoken normalization of fees, dates, negations and units against the accepted text.

## Observability and privacy

Record append-only events keyed by trace ID, thread, turn, attempt, stage, start, elapsed milliseconds, outcome and reason. Include model ID, token usage when available, article versions, claim verdicts and review actor. Separate protected evidence from operational logs. Exclude secrets, full prompts, raw audio and customer text from logs. Discard audio buffers after use.

Measure queue wait, transcription, retrieval, draft, verification, commit and first audio separately. Measure customer wait from text submit or end of speech to published text or handoff. Compute pass rate over checked turns and handoff rate over decided turns, counting each turn once. Display missing samples as unavailable. Show the last heartbeat even when no jobs run. Start with 7-day event retention for synthetic demos and provide a demo data reset. Decide retention for customer data before real use.
