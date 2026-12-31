# Trailhead Outfitters · Support system specification

29 December 2026 · Policy v8 with local manual interpretation · Local demonstration with synthetic data

## 1. Product outcome

A customer asks a question in chat or speaks during a browser call. The agent finds the relevant public instructions or checks the customer's records. It gives a short, supported answer, asks for missing information, or holds the conversation for staff. A customer can preview a return and explicitly confirm it. Staff inspect the evidence, handle exceptions and control refunds.

The **Start call** button simulates a phone conversation inside the current browser chat. It uses the microphone and speaker. Real phone numbers, dialing and telephone network integration are outside project scope.

The engineering question is whether the system can distinguish similar instructions, protect private facts, and stop when evidence is too weak. The [benchmark](docs/benchmark.md) separates search quality from the decision to send. [Setup](docs/setup.md) and [phase status](docs/plan.md) explain how to reproduce the demonstration.

## 2. Where each answer comes from

| Customer request | Authority | Processing path | Customer outcome |
|---|---|---|---|
| Which cover fits PK-101 in a downpour? | Active product manual | Hybrid retrieval → rerank → draft → verify | Cloud C12 recommendation with a link to the compatibility section |
| My bottle drips around the cap. What should I check first? | Public troubleshooting guide | Retrieve by meaning without a product code → compare relevance and margin | Staff review with current guide candidates |
| Is return shipping always free? | Versioned RET-1 | Approved question or semantic candidate → public FAQ retrieval → whole-answer check | All exceptions and the $7.95 fee |
| Where is my order TH-1001? | Signed-in customer's order lines | Scoped SQL read → deterministic rendering → re-read | Separate status for jacket and daypack |
| Can I return my order TH-2001? | Delivery, membership at purchase, final-sale flag and RET-v1 | Scoped read → calculate dates → recheck | Fleece deadline and mug exception |
| Open a return for one jacket | Customer confirmation and current order state | Preview → confirm → transactional eligibility check | Return receipt or review case |
| I was charged twice | Priority support staff | Escalate → interrupt → staff response | Priority handoff, with no automatic refund |

Product documents are a good use of retrieval-augmented generation (RAG). Product names overlap, accessories vary by variant, and customers describe problems in their own words. Staff can update a manual without retraining the model. A similarity score cannot establish ownership, compute a deadline or authorize a payment. Those decisions use session identity, exact records and code.

## 3. Runtime and trust boundaries

~~~mermaid
flowchart TD
  Voice[Microphone] --> STT[Local speech recognition]
  STT --> Endpoint[Final utterance]
  Endpoint --> API
  Chat[Typed question] --> API[FastAPI validation and owner check]
  API --> Queue[(SQL turns)]
  Queue --> Worker[Claim lease]
  Worker --> Route{LangGraph route}
  Route -->|approved FAQ| FAQ[Retrieve public answer]
  Route -->|product or guide candidate| Manuals[Hybrid search and reranking]
  Route -->|account status| Store[Customer-scoped database read]
  Route -->|sensitive or uncertain| Human[Human interrupt]
  Route -->|missing topic| Commit
  FAQ --> Draft[Extract or call configured model]
  Manuals -->|accepted| Draft
  Manuals -->|weak or ambiguous| Human
  Draft --> Verify[Check source version and full answer]
  Verify -->|review| Human
  Verify -->|eligible| Commit[Worker revalidation and fenced commit]
  Store --> Commit
  Store -->|exception| Human
  Human --> Pause[(Turn and checkpoint)]
  Pause --> Staff[Staff reply and resume]
  Staff --> Published[(Published reply)]
  Commit -->|current| Published
  Commit -->|changed| Review[SQL staff review]
  Published --> UI[Customer history and optional Kokoro audio]
~~~

FastAPI owns authentication, authorization and command inputs. The SQL queue owns delivery, retries and publication. LangGraph owns the decision within a claimed turn. The drafting model has no database tools, account privileges or ability to send. The staff portal uses a separate role. Customer and staff commands always cross an authenticated API boundary.

## 4. One turn, step by step

1. **Capture.** The browser listens from Start call until hang-up. The [worklet](ui/endpoint.js) sends growing audio snapshots for interim recognition during long speech and after 136 ms of quiet. A 480 ms pause ends a turn. If speech resumes, the final recognition includes the new speech. The [recognition queue](ui/recognition.js) keeps one running and one newest pending snapshot. Only the final transcript can enter the shared turn queue. A 29-second overrun discards the utterance. Silero checks speech. English can use a persistent local Metal Whisper worker. Hindi and Hinglish use experimental ONNX recognition. Kokoro schedules verified audio one sentence or long opening clause at a time. New speech interrupts playback. The browser may prepare the most recent published opening at call start. The [playback endpoint](app/api/voice.py) authorizes each request and confirms an identical opening before reusing a call-local buffer.
2. **Accept.** [Thread endpoints](app/api/threads.py) validate strict fields, length, channel and message ID, check the signed-in owner, and redact detected credentials. Repeating an identical message ID returns the prior receipt. Conflicting input returns 409. A thread permits one queued or running turn at a time.
3. **Claim.** The [worker](app/worker.py) records a heartbeat and leases a turn for 120 seconds. It reads membership-independent support tier and thread ownership from SQL. The graph receives the sanitized question, tier, ownership, customer ID and turn metadata needed for bounded follow-ups. The LangGraph execution key is the turn ID. Conversation history and ownership live in SQL.
4. **Route.** The [policy](app/agent/policy.py) checks sensitive input, existing staff control, exact FAQ candidates and local semantic intent. Mixed clauses get additional risk checks. VIP and sensitive work stays with staff. A missing topic gets a fixed clarification. An uncertain message up to 400 characters can attempt manual retrieval. The [manual decision](app/agent/manual.py) requires an accepted, unambiguous public source. [Reviewed forms](app/agent/coverage.py) can establish coverage directly. For other phrasings the offline worker can ask a local model whether that passage answers the entire request. Unsupported attributes and unresolved conflicts stay with staff. [Memory](app/agent/memory.py) resolves supported references like “How do I clean it?” from verified, owner-scoped context as described in section 11. The worker checks that binding again before publication. Store tools reread scoped records. A retrieval attempt alone gives no permission to publish.
5. **Acquire evidence.** Each branch returns an answer candidate or an explicit disposition. The store branch uses deterministic templates. The FAQ and manual branches provide a source ID and evidence to the drafting node. The [retrieval design](docs/integration.md) details candidate generation and scoring.
6. **Draft.** Offline mode extracts the approved passage. The optional local selector sees the sanitized question with any resolved product reference and options from one section. It may select an option or abstain. An optional provider receives one selected passage, ID, version and canonical topic. Manual generation can produce a conversational paraphrase for staff. The provider never sees the customer table, order history or full search results. The offline benchmark measures retrieval and routing without a hosted LLM.
7. **Verify.** The [checker](app/agent/verification.py) requires an affirmative answerable field, expected source, unchanged version and an exact full quotation and draft for automatic sending. After full verification the worker can extract one independent fact sentence with its product heading from pack compatibility, duffel specs or tent specs. It reconstructs the selection at commit. All other sections stay intact. A fluent paraphrase can omit a condition. Staff must check it. A local span reader and optional sentence-level NLI diagnostics are advisory. See [audit results](docs/benchmark.md). Invalid output, missing evidence and quota errors stay private.
8. **Pause or commit.** For review or escalation the graph calls interrupt. The worker saves the pause with the turn. For a proposed send it checks the lease, revision, thread ownership, reply and current source again. A stale result cannot overwrite another decision. Store replies are rendered again from current scoped records.
9. **Deliver.** Only published responses appear in customer history. The source link resolves to an approved public passage. Drafts, candidate scores, staff reasons and snapshot payloads stay private. A staff reply is attributed to a person.
10. **Observe.** Staff inspect the path, stage times, selected evidence, candidate IDs, rank scores, eligibility, verification and queue age. Optional OpenTelemetry spans cover the worker attempt and graph nodes. Application traces remain available without an external collector.

## 5. Graph contract

[StateGraph implementation](app/agent/engine.py) · [pause adapter](app/agent/checkpoints.py) · [integration tests](tests/test_graph.py)

| Node | Inputs | Outputs and next step |
|---|---|---|
| route | Sanitized turn and policy context | Branch selection, intent and similarity, or final disposition |
| faq | Approved intent or canonical question and public catalog | Source and evidence for draft, or review |
| manuals | Current question and approved corpus | Ranked passage IDs, acceptance, one selected block for draft, or review |
| store | Customer ID from the session and a bounded plan | One scoped read per visit, then another check, clarification, verified response or staff review |
| draft | Selected source and evidence | Strict structured proposal plus provider metadata, or review |
| verify | Proposal and matching approved evidence | Send proposal, rejection or required approval |
| human | Held disposition and staff-provided reply | Resume returns the validated reply to the staff transaction |

A graph run uses a per-turn in-memory checkpointer. Only the last interrupted state and its pending writes are serialized into graph_pauses. A fresh graph instance can restore them for Command(resume=...). The staff endpoint locks the thread and checks the revision first. It consumes the pause and publishes in one transaction. If publication rolls back, the pause remains. Legacy reviews and holds created by the worker after the graph ends can proceed through the SQL review path.

A crash before publication can replay computation, including a provider request. The worker fences the final write. This design does not promise exactly-once model billing or a checkpoint after every successful node. Checkpoint data is private application state. Restrict database writers, apply retention controls and test outstanding pauses before upgrading LangGraph or its serializer.

## 6. Knowledge and commerce lifecycle

The [manual corpus](data/knowledge.jsonl) contains 250 products, eight public guides and two deliberately excluded records. The [generator](evals/build_corpus.py) writes deterministic records. Documents produce 758 independently retrievable, active public sections. Family-level rules vary capacity, materials, dimensions, compatibility and care by fictional variant. This is a controlled similarity problem with close alternatives. It is small enough for exact CPU vector search.

FAQ approvals and corpus approval are separate. Any byte change to the corpus invalidates the current digest. An editor regenerates the candidate dataset, reviews the diff, confirms public scope, updates the approval digest in a reviewed change, restarts workers and reruns retrieval, exclusions and stale-source tests. Keep the previous approved data and digest together for rollback. Never auto-approve an import.

[Commerce specification](docs/commerce.md) covers signed-in ownership, 30/45/60-day windows, partial returns, fees, approvals and audit events. A product recommendation never reserves inventory. A customer must select the item and confirm a current preview. Processing acceptance for cancellations, exchanges, replacements, address changes or missing deliveries records a staff task. External fulfillment and financial settlement are outside this demo.

## 7. Operating modes and failure handling

| Condition | Required behavior |
|---|---|
| Normal installation | AUTO_REPLY and AUTO_MANUALS default to false. Staff review substantive replies. |
| Isolated showcase | Local SQLite, customer picker, offline drafting and both automatic gates enabled. Staff still require a password. |
| Missing or changed manual corpus | No approved manual answer. Hold the request. |
| Low relevance, competing variants or unseen code | Withhold the proposed answer. Show the ranking to staff when available. |
| Provider disabled or unavailable | Explicit offline mode extracts evidence. Invalid configuration or unavailable hosted service cannot silently choose a different model. |
| Worker exception | Retry up to three total attempts. Exhaustion leads to staff review. |
| Duplicate confirmation or stale reviewer | Return the existing receipt or reject the conflict. Do not repeat a transaction. |
| Voice failure | Leave text usable. Never play an unverified model draft. |

## 8. Acceptance and deployment

See the [monitored deployment](docs/deployment.md) and [reviewed examples](docs/review.md). Run the [evaluation workflow](docs/evaluations.md). Demonstrate one supported product, a similar product, an excluded record, an ambiguous question, a cross-account request, an urgent mixed request and a staff resume. Report top-one accuracy, Recall@5 and MRR@5 separately from coverage and wrong sends. Repeat with independently authored questions before estimating user-facing quality.

The current release is a local engineering demonstration. [Operational design](docs/operations.md) covers persistent vectors, caches, context, external API identity, worker readiness and telemetry. [Queue tests](docs/load.md) exercised both SQLite and PostgreSQL. [Deployment gates](docs/plan.md) include privacy review, authenticated production integrations, independent relevance labels, human response quality assessment, load and failure testing, and alert delivery. No production traffic, real merchant connection or paid inference is required for the offline demonstration.

## 9. Delivery investigations and human handoff

A signed-in customer can report a missing item, a damaged item or both. Text and final voice transcripts use the same workflow. Try C01 in a new thread with “My order arrived yesterday, but one thing is missing, and the other one is broken.” Answer “the daypack”, “the jacket”, then “the zipper is stuck”. The agent reports the recorded shipment status. It does not verify the customer's claimed delivery date, infer physical damage or promise a remedy.

1. **Route.** Sensitive, urgent, payment, VIP and staff decisions retain priority. For eligible uncertain or incomplete turns, [incident recognition](app/agent/incidents.py) compares the message and clauses with local BGE examples. Item names and final-word references come from the authenticated store. A short item answer can fill the outstanding question.
2. **Remember.** [Delivery state](app/agent/investigation.py) reads prior turns until a 48-hour inactivity gap on the same account, starting in the active thread. A verified investigation can survive a tracking or FAQ interruption. Human replies end this automatic context. General product memory retains its separate 30-minute bound.
3. **Investigate.** Match a scoped order, requesting its number if ambiguous. For an unnamed delivery, a single order with delivered lines is the default candidate. Track the missing and damaged items separately. Ask only for outstanding items, then the damage description. Record customer statements separately from shipment and service records. A one-unit damaged return preview is a hypothetical staff aid. The worker rechecks the preceding investigation, store snapshot and exact rendered clarification before publishing.
4. **Hand off.** Conflicting references, repeated lack of progress, the clarification limit or a report requiring action go to review. A new held turn and its [ticket](app/storage/tickets.py) commit together. One open SUP reference per thread groups follow-ups. Escalation raises priority. Customer history contains the reference. Staff can search for it and inspect the account, original requests, findings, policy preview where relevant, outstanding detail, suggested next step, saved evidence, candidate links and live scoped records. Staff reply per held turn. Explicit release after all pending turns are answered closes the ticket. Previous held turns have no retroactive ticket.

**Limits.** English semantic examples are heuristic. One active report supports one item per issue type and a single order. Repeated identical products, mixed languages and complex corrections can require staff. The 48-hour inactivity boundary and five-message clarification limit are local demo choices. Case grouping is thread-specific. There is no external ticket sync, automatic replacement, settlement or carrier write.

## 10. Planning investigations across tools

**Example.** Sign in as C01 and ask “Where is my order? Can I return it?” The store has multiple orders, so the agent asks which one. An approved product question such as “Which cover fits PK-101 in a downpour?” can interrupt the conversation. Answer “The jacket”. The agent resolves the unique owned line, runs the outstanding shipment and return checks, and combines the current facts. “What about the daypack?” repeats those checks for a different line. A replacement request requires staff.

**Planning.** In the LangGraph route node, whole-message policy and clause-level semantic classification feed the [planner](app/agent/planner.py). A typed plan permits up to six scoped reads on messages up to 400 characters. Each read specifies a tool, an order reference if available and an optional line. The agent can investigate different orders when each clause identifies its own order. Unsupported combinations, payments and requests for changes cannot authorize automatic completion. Recognized cancellations and address changes request shipment evidence. Exchanges and replacements also request return eligibility as context. Return eligibility does not grant replacement approval.

**Execution.** The [store node](app/agent/plan_execution.py) runs one read per graph visit. It records each result and timing, then examines the remaining calls. A failed refund adds shipment and policy checks within the budget, and ends in staff review. No tool can modify fulfillment or issue a refund. A combined store and product request can gather an approved-corpus shortlist for staff, without sending private records to a model. Standalone manual and FAQ questions use the existing verified retrieval paths.

**Conversation.** When order selection is outstanding, the next order number or unique item name can resume the saved reads. Short follow-ups use only verified automated state from the same owner, preferring the active thread and observing a 48-hour inactivity boundary for plans. In the active thread, pronouns have a 30-minute inactivity limit. An ambiguous prior set of orders must not supply a silent default. An unsuccessful second lookup goes to staff.

**Decision.** The worker checks the lease, thread ownership, any parent binding, each scoped result and the combined text before publishing. Changes to even one source hold the full reply. Staff see the saved tool outputs, policy text and source records in the ticket alongside current matching records. No customer-facing trace, draft or tool arguments are exposed.

**Limits.** The controller uses local semantic classification and deterministic tool selection. It is bounded to supported store tools and reviewed public sources. Arbitrary tasks, free-form corrections, simultaneous unrelated topics, multilingual dialogue and cross-thread memory still require broader validation. Unrecognized phrasing can route to staff.

## 11. Conversation continuity and feedback

A session is an authenticated conversation thread. A new call in the same thread shares its history. The English Metal recognizer receives approved public FAQ titles excluding greetings, introductions and thanks as vocabulary context and discards prior transcription context. The text and voice policy remains identical. Neutral exchanges such as a greeting or gift wrapping can interrupt a product question without changing the product. There is no message-count cutoff. An unresolved investigation or another product blocks a stale product reference. If the active thread has no substantive context, the most recent earlier thread for this account can supply a verified reference or pending clarification within 48 hours. The previous answer must have finished before the new thread started. Skip staff-owned threads. Human answers, disputes, incomplete turns and gaps end the chain. Recheck bindings and read the store again before publication. Never reuse old prices, approval or settlement as current facts.

[Order selection](app/agent/order_focus.py) uses the authenticated account. A recent-orders request shows up to three order numbers and their item names. A single latest order requires a unique newest placement date. “The other order” requires one prior order and exactly one alternative. Unclear choices prompt selection. An item reference can narrow a status or eligibility read to one owned line. A high-confidence correction such as “Sorry, I meant the jacket” can repeat a single prior verified lookup for the newly selected line. The [policy](docs/policy.md) limits this to read-only operations.

A public return question can use two or three distinct approved articles. Retrieve each clause independently and bind the ordered answers and their versions together. If any source fails, hold the entire answer.

On request, [recap](app/agent/recap.py) reconstructs up to three distinct topics from the most recently active other thread before this one started. Include verified automated answers finished before that boundary. Check public versions and omit disputed replies, free text, staff messages, balances and order numbers. Recompute before commit. A summary can remind the customer what to ask about. A new order question always uses current scoped evidence.

Customers may rate a published reply helpful, incorrect or incomplete. The latest rating replaces that customer’s earlier rating on the turn. A negative rating stops automatic follow-up binding and appears in the staff filter. Staff can record one assessment per negative rating revision. Keep the reviewer, time and finding separate from customer history. Staff should reproduce the issue with synthetic facts, write the expected outcome before tuning, review the fix and rerun the release suite. Feedback never changes approvals or trains the classifier directly.
