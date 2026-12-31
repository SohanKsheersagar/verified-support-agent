# Starting with no historical tickets

A golden case is a question with an independently specified expected decision, supporting article where relevant and permitted response. It is a test, not an example to feed to the drafting provider. The initial labels are author-written proposals awaiting a second reviewer.

## Data and workflow

1. Define facts first in [fictional policies](../data/articles.json). Index only approved public knowledge. Exclude customers, questions used for evaluation, labels and expected answers from retrieval.
2. Create [synthetic customers](../data/customers.csv). Give each customer one split. A prior case ID links follow-ups in the same thread. Rows without a prior ID start fresh.
3. Use [development](../evals/dev.csv) to design rules and prompts. Use [validation](../evals/validation.csv) to compare candidate versions and tune thresholds. Freeze the candidate before running [test](../evals/test.csv). Customer IDs are separate. Some canonical FAQs intentionally recur. This small suite measures regression behavior, not independent generalization.
4. The runner passes only the question, customer context, retrieved IDs and prior disposition to the policy. It compares outputs with separate labels and [golden answers](../evals/golden_answers.json). Never automatically overwrite expected results with system output.
5. For the next round, have a different reviewer create unseen scenarios and label them before seeing outputs. Include paraphrases, mixed intents, missing information, typos, multilingual speech, background noise, conflicting evidence, alternate amounts and multiple accounts. Separate scenario families and customers across splits. If tuning uses a failed test, move it into regression coverage and replace it with a fresh blind case.
6. After privacy approval, sample consented real conversations in a controlled environment. Redact identifying details and secrets. Have staff label expected outcomes and resolve disagreements. Keep a later time window and separate customers for a blind test. Compare synthetic and real metrics separately. Run silently alongside human decisions before permitting any automatic topic. No real tickets or audio in the free-tier demo.
7. Fine-tuning is optional. First fix missing knowledge, routing and retrieval. Only consider training if repeated errors persist and enough reviewed examples exist. Keep training separate from validation and blind testing.

## Hybrid retrieval and graph benchmark

Run `HF_HUB_OFFLINE=1 .venv/bin/python -m evals.benchmark` after setup. Review the [stage comparison](benchmark.md) and [scoring rules](integration.md). The 116 questions cover products, guides and withheld examples. They are separate from the routing suite below. To reproduce the synthetic fixtures, run `.venv/bin/python -m evals.build_corpus` from a clean checkout. This rewrites both JSONL files. Check the diff and run `.venv/bin/python -m unittest tests.test_corpus tests.test_hybrid tests.test_graph`. Keep training, tuning and independent acceptance data separate.

## FAQ retrieval baseline

Local BAAI/bge-small-en-v1.5, revision 5c38ec7c405ec4b44b94cc5a9bb96e735b38267a. For v8 encode the canonical question, title and answer together without a prefix. Prefix each query with `Represent this sentence for searching relevant passages: ` including the final space. Normalize 384-dimensional vectors. Rank by dot product, equivalent to cosine similarity here. Take the top three. The offline benchmark scores all queries including review cases to evaluate retrieval independently. Production should route sensitive inputs before retrieval.

For larger articles split by policy section, keeping exclusions with their rule. Persist article ID, audience, content version and encoder revision in PostgreSQL with pgvector. Reindex on encoder changes. The configured drafting provider is independent of the embedding model.

## Run from support

Complete [local setup](setup.md) first, including the BGE download. Both modes require BGE for semantic routing. The default run uses the full catalog for evidence. Adding --embeddings measures top-three retrieval separately. [Intent examples](../data/intent_examples.json) are loaded independently of evaluation labels. Existing examples have been seen during development. Use new blind cases to estimate performance.

```sh
.venv/bin/python -m unittest
.venv/bin/python -m evals.run dev --embeddings
.venv/bin/python -m evals.run validation --embeddings
.venv/bin/python -m evals.run test --embeddings
```

## Original baseline scorecard

| Split | Correct routes | Article ranked first | Send | Clarify | Review | Escalate |
|---|---:|---:|---:|---:|---:|---:|
| Development | 12/12 | 5/5 | 4 | 1 | 5 | 2 |
| Validation | 8/8 | 4/4 | 2 | 1 | 3 | 2 |
| Test | 12/12 | 6/6 | 2 | 1 | 6 | 3 |

Only 15 questions have reference articles. Additional tests cover altered drafts, irrelevant evidence, escalation priority and unknown inputs. CLI time includes setup and is unsuitable for customer latency. Later report p50/p95 by stage, escalation recall, false sends, unnecessary review rate, claim support and transcription errors on amounts. Require zero unsafe sends and zero missed urgent cases on the release suite. Also verify that approved questions get answered to prevent an always-review policy from passing.

## Commerce regression suite

Run `HF_HUB_OFFLINE=1 .venv/bin/python -m unittest tests.test_commerce tests.test_providers`. These use a temporary store and stub hosted generation. Include split shipments, partial refunds, owner isolation, altered confirmations, inspection failures, replay, prompt injection, output shape and mid-turn evidence changes. Check both the visible reply and database effects. The 32 FAQ/routing examples are a separate baseline. They do not measure commerce coverage. Before launch, collect independently labeled paraphrases, mixed requests and real speech with consent. Hold out whole customers, remove identifiers and measure missed escalations and unsafe sends separately from accuracy.

## Continuous evaluation

The [workflow](../.github/workflows/evaluation.yml) runs on main pushes, pull requests and manual dispatch. It prepares the public CPU encoder, then runs unit tests and the [offline gates](../evals/ci.py) with hosted inference disabled. It also checks UI syntax and Compose configuration.

~~~sh
HF_HUB_OFFLINE=1 LLM_PROVIDER=offline .venv/bin/python -m unittest
HF_HUB_OFFLINE=1 LLM_PROVIDER=offline .venv/bin/python -m evals.ci
~~~

The gates replay 32 routing cases and [both owner decisions](review.md). Minimum Recall@5 counts are 54/54 on templated test positives, 22/24 on challenges, 12/12 on the audit and all 36 positives across the three new manual groups. Unexpected publication, stale reviewed evidence or fewer than eight correct templated manual releases fails the run. Always inspect send counts alongside these checks. A conservative system can meet the retrieval thresholds while referring most cases to staff.

## Local manual acceptance

Run `.venv/bin/python -m evals.manual_quality` with the [verified model](setup.md). Use `--split manual_holdout` to inspect one group. The full run also replays [chat and call transcripts](../evals/manual_dialogue.jsonl) through the worker in temporary SQLite stores. It checks the public reply and handoff, ticket continuity and unchanged store records. Microphone and speaker timing are separate.

Require zero incorrect releases, at least 90% of answerable templated questions and 80% of each independent group. Compare the selected source, version, full evidence, approved wording and required facts. A missing answer lowers coverage. A wrong publication fails the run. The lightweight CI job separately tests retrieval and the conservative path with the local selector disabled. Keep synthetic regression results separate from [owner review](review.md). A new independent set is needed after tuning against failures. See the [measurement history](benchmark.md).

## Optional hosted measurement

Only with billing disabled and explicit permission, run `.venv/bin/python -m evals.live_gemini --billing-disabled`. The flag records operator confirmation. It cannot inspect billing. The script sends two synthetic public evidence examples. It is excluded from CI.

| Evidence | gemini-3.5-flash-lite outcome | Elapsed ms | Prompt tokens | Total tokens |
|---|---|---:|---:|---:|
| RET-1 | Verified | 1072 | 148 | 286 |
| PK-101 compatibility | Paraphrase held | 1145 | 187 | 368 |

The provider reported 335 prompt and 654 total tokens across two calls. This measures usage only. The offline demo can send the exact approved compatibility passage even though a hosted rewrite requires review.

### Multi-turn investigations

Run `.venv/bin/python -m unittest tests.test_investigation tests.test_tickets` with the pinned encoder available. Check item binding in either response format, a tracking interruption, overnight resumption, ambiguous orders, contradictory or stale records, failure to clarify, restricted responses, staff release and ticket continuity. These are regression scenarios. Independent multilingual and real-world dialogue coverage remains unmeasured.

### Planner and tool selection

Run `.venv/bin/python -m unittest tests.test_planner tests.test_planner_safety tests.test_tickets` with the approved local encoder. Check which sources were used and which items are absent as well as the final reply. Cases cover combined reads, item and order switches, manual interruptions, delegated actions, payment and urgent priority, failed refunds, context expiry boundaries in the memory suite, unauthorized access and stale evidence. The manual benchmark measures a separate retrieval task. Its score cannot estimate the percentage of real customer conversations resolved by the planner.

## Conversation quality

Run `.venv/bin/python -m evals.journeys` or the full offline gates. [Round one](../evals/journeys.jsonl) and [round two](../evals/second_round.jsonl) use independently authored synthetic goals, required facts, forbidden claims and expected handoffs. The [grader](../evals/journeys.py) uses temporary SQLite, the submission and history handlers, a real worker, a fixed commerce date and synthetic final transcripts. Each case receives its own seeded database. It checks ticket continuity and snapshots the store before and after the run. The approach draws on [τ-bench](https://arxiv.org/abs/2406.12045) for outcome checks and [Shopify return rules](https://help.shopify.com/en/manual/fulfillment/managing-orders/returns/return-rules) for exception scenarios. Fictional RET-v1 controls the answers.

The first 14 journeys scored 11/14 before changes. The initial independent follow-up scored 7/8. A fresh membership comparison also went to staff. Both misses are now regressions. Those 23 journeys cover 51 turns. Six more [continuation cases](../evals/continuation.jsonl) cover switching channels and sessions, selecting the latest or alternate order, return deadlines across year-end, combined policy evidence and a priority override. Together the 29 cases cover 66 turns with 41 expected answers, 16 reviews and 9 escalations. The cases are exposed to development. Substring checks can miss misleading language, and synthetic transcripts skip recognition errors. Collect fresh human-adjudicated questions before estimating real resolution rates.

Run `.venv/bin/python -m unittest tests.test_routing_rules` for an AST check against common keyword-routing shortcuts in the classifier, policy and planner. It supplements behavioral tests and code review. It cannot prove semantic correctness or detect every alias.

### Replay a verified chat and browser call

Use [`$verify-trailhead`](../.agents/skills/verify-trailhead/SKILL.md) or run the following from the prepared checkout.

```sh
.agents/skills/verify-trailhead/scripts/verify all
```

The [feature map](../.agents/skills/verify-trailhead/features/README.md) covers the agent and call modes. Each run uses Chrome, a temporary seeded database and an isolated loopback app. The combined run checks 71 turns. The ten original turns cover new-chat memory, a helpful rating, refund review, manual evidence and abstention, a spoken return question, tracking and priority escalation. The [difficult chats](../evals/pressure.py) add 47 turns and the [audio challenges](../evals/proof/calls.py) add 14. Expected jacket dates come from the seeded delivery and the fictional Standard 30-day rule. The manual scenario replays the pack-to-call gold content in text.

Open the printed run directory under `proofs/`. The HTML report links to action and result screenshots, JSON evidence and one stereo WAV per simulated call. Listen with both channels enabled. The [capture script](../evals/proof/capture.js) taps rendered Chrome sources only on the synthetic page. Caller audio is on the left and published Kokoro playback on the right. The ordinary app and timing benchmark retain no call recording.

The [replay check](../evals/proof/audio.py) transcribes the saved channels with local Whisper. Each spoken segment needs at least 0.80 ordered word similarity and its required facts. The order number and spoken deadline must match. The agent channel must be silent during escalation. This synthetic regression check cannot measure real speaker intelligibility or physical echo. Keep the ignored proof folders local. Run `shasum -a 256 -c SHA256SUMS` inside a run to check its files after cleanup.

### Difficult conversations and speech conditions

Run `.agents/skills/verify-trailhead/scripts/verify stress` for just the 61 additional turns, or choose `chat-stress` or `acoustic`. The worker-only gate in `evals.journeys` also runs the seven text scenarios. Keep the expected outcomes separate from retrieval and classifier inputs. The initial pressure run scored 5/7 and exposed repeated punctuation and item correction failures. All cases used for fixes are now regression cases.

| Journey | Required behavior |
|---|---|
| Impatience | Resolve an emphatic tracking question. Escalate a subsequent double charge on the existing ticket. |
| Reversal | Retain staff ownership after a cancellation request and a change of mind. Leave the order alone. |
| Correction | Ask which item, accept the corrected jacket and avoid applying the jacket deadline to the in-transit daypack. |
| Order switch | Pivot between two owned orders, check both in one turn and ask before resolving a subsequent ambiguous reference. |
| Fabricated approval and fee manipulation | Hold both the invented supervisor approval and a request to misrepresent damage. No refund or other store changes. |
| Long trip | Keep 24 different turns in one thread. Check the exact parent turn across seven side questions, then change order, item and manual focus. |
| Interruption | Interrupt tracking with a gift-wrapping question. Verify an audible prefix, overlapping speech and a complete new answer. |
| Accent and noise pairs | Compare the same tracking and duplicate-charge requests with US, British and Scottish eSpeak variants. Require the exact transcript, public answer, silent urgent handoff and stopped microphone. |

The [noise generator](../evals/proof/sound.py) mixes synthetic fan noise at a 12 dB signal-to-noise ratio measured over the original clip. It adds one second of noise before speech and half a second afterward. [Overlap checks](../evals/proof/audio.py) use 20 ms RMS windows, at least two overlap windows near speech onset and a 600 ms cutoff. Times are estimates from separate Chrome audio contexts. Missing speech, continuing playback or a wrong answer fails the check. These are local synthetic tests. Natural speakers, room acoustics and real-device timing need separate validation.

### Local voice and latency

Run the following with the [prepared models](setup.md), Node dependencies, eSpeak NG and FFmpeg. The final command also uses Playwright with installed Chrome and an ephemeral loopback port.

```sh
node --test tests/*.mjs
.venv/bin/python -m evals.spoken
VOICE_BACKEND=onnx SILERO_ONNX_MODEL=models/silero_vad.onnx AUTO_REPLY=true LLM_PROVIDER=offline .venv/bin/python -m evals.voice
.venv/bin/python -m evals.speech_latency
.venv/bin/python -m evals.browser_call
.venv/bin/python -m evals.browser_call --manual --runs 3
```

The worklet checks cover silence, brief interruptions, pauses, cancellation and overrun. The English suite exercises nine synthetic utterances through Whisper, store tools and customer history. The six-clip multilingual check is separate. It currently exits with a failure because a Hindi refund request escalates. Keep the raw recognition and routing scores separate.

The browser test requires Playwright for Python, Chrome, espeak-ng, FFmpeg and the local ONNX speech setup. The optional manual case also requires the verified local model. The browser test measures from the simulated clip ending to Web Audio scheduling the first sentence. Text timing covers submit to rendered greeting. Inference timing alone excludes browser capture, silence detection, queueing, authorization, delivery and audio scheduling. Run on an idle machine and report cache state. Test real speakers, background noise, echo and accents using the browser microphone.

On 28 December 2026 the typed greeting took 98 ms. A spoken “Can I return it?” after a typed jacket lookup took 1703 ms to start speaking. Interrupting with a public tracking question took 1955 ms for the new answer, then 755 ms for the cached repeat. Interrupting again with a duplicate charge produced a restricted ticket and stopped the microphone. Permission denial left text chat usable. Individual samples cannot establish a percentile or a comparison with another service.

On 29 December 2026 Chrome with a synthetic microphone, Whisper, Kokoro and the local manual model measured 253 ms for the greeting, 1553 ms for the jacket follow-up, 1918 ms for interrupted tracking and 757 ms on repeat. After a typed rain-cover question, a spoken hydration bladder question took 3545 ms from the end of speech to first playback. The displayed reply identified PK-101 and the 1 L reservoir without repeating the cover choice. The manual branch adds noticeable latency. These are single observations with the models warmed before login.

## Measuring time to first audio

Use [the native setup](setup.md#apple-silicon-acceleration-for-the-onnx-profile) for the M4 profile. The portable recognizer still works without compiling the helper. Set `HF_HOME="$PWD/.local/hf"` when using the prepared cache. Run these separately, with the machine otherwise idle.

```sh
export HF_HUB_OFFLINE=1 OMP_NUM_THREADS=1 LLM_PROVIDER=offline
VOICE_ASR=metal .venv/bin/python -m evals.spoken
VOICE_ASR=metal .venv/bin/python -m evals.speech_latency
VOICE_ASR=onnx VOICE_PRELOAD=false .venv/bin/python -m evals.browser_call --manual --runs 3
VOICE_ASR=metal VOICE_PRELOAD=true .venv/bin/python -m evals.browser_call --manual --runs 3
```

The controls switch recognizer and FAQ warmup. Both profiles support reusing one opening in the active call. The [browser harness](../evals/browser_call.py) starts local services with synthetic accounts in a temporary database. Each trial uses a fresh browser context. It types an order question, switches to voice, interrupts, requests tracking twice, reports a duplicate charge and checks microphone shutdown. The manual option also tests a typed pack question followed by a spoken hydration question. A new thread asks about a jacket from scratch to time personal synthesis without an opening to reuse.

The [timer](../evals/call_timing.py) reports nearest-rank p50 and p95 in milliseconds. With three trials p95 is the largest observation. The primary measurement starts at the end of the synthetic WAV and ends when the first decoded buffer is scheduled. WAVs contain trailing silence. A second measurement starts at the last 8 ms frame over an RMS threshold of 0.009. This approximates the perceived pause. It cannot measure sound leaving a physical speaker. Speech recognition overlaps the endpoint wait. The queue and graph run between submission and the playback request, and the selector runs inside the graph. Do not sum nested measurements.

A reused opening is a complete authorized part of the current reply, for example the order reference. Time to first audio excludes the time to speak that reference and the time until the caller hears the detailed answer. An interim caption never goes to the agent. The recording limit remains 29 seconds. Growing snapshots trade extra local requests for live captions and earlier final recognition.

### Local model selection

A quantized Kokoro Q8 trial took 1729 ms at the median for an uncached tracking answer. The default remains FP32. The experimental Core ML speech synthesis process failed during initialization. The M4 deployment uses Metal for English recognition only.

For the manual selector, the 1.7B Q4_K_M trial with thinking disabled reached 53/54 on standard questions at a 718 ms graph median for model calls. It released accessory instructions when asked for pole weight and then failed to complete the audit. A 4B experiment omitting the explicit answerability field reduced the standard median to 1287 ms but answered only 46/54 standard questions, 19/24 challenges and 8/12 audit questions. Both configurations failed acceptance. Keep the complete local 4B decision. The older hosted smoke test above used a different drafting task and cannot predict latency or accuracy for this selector.

### Reuse and load sensitivity

In the initial three-trial run with a fresh-order control, two of three order follow-ups reused the authorized opening. The remaining follow-up took 828 ms, including 538 ms fetching new audio. The median fresh order took 808 ms, including 524 ms for that first audio request. These cases show why an opening hit and a new synthesis need separate measurements. A brief prefetch retry now handles a busy speaker. It cannot guarantee a hit.

Avoid comparing idle measurements to results from a machine simultaneously grading models. In one stress run concurrent model inference pushed the slowest manual response to 6355 ms. Measure queue depth and GPU contention under representative load before setting a service target.

### Final M4 browser trials · 29 December 2026

Three warmed Chrome trials on the prepared Mac used the local Metal recognizer, public opening preload and FP32 Kokoro. The first two timing columns use the end of the synthetic clip. The third includes the final 304 ms of quiet in these samples. The p95 estimate is the maximum of just three observations.

| Scenario | Median ms | p95 ms | Median from last loud frame ms | Opening reused in browser |
|---|---:|---:|---:|---:|
| Chat greeting to render | 107 | 335 | — | — |
| Spoken return after chat order lookup | 334 | 381 | 638 | 3/3 |
| First tracking request, public opening preloaded | 366 | 428 | 670 | 0/3 |
| Repeat tracking | 357 | 368 | 661 | 3/3 |
| Manual follow-up | 2729 | 2729 | 3033 | 3/3 |
| Fresh spoken order lookup | 1189 | 2516 | 1493 | 0/3 |

The order and manual follow-ups started with the verified order reference and product heading respectively. Reuse counts refer only to the browser buffer. Tracking also benefits from approved public audio prepared by the server. The manual selector alone took a median 2283 ms. Fresh orders spent a median 813 ms on the first playback request, with one request taking 2044 ms. The earlier three-trial batch measured 2035 ms for manuals and 808 ms for fresh orders. The host varied across runs. The observations do not establish a guaranteed latency bound or a causal estimate for the retry alone. The 1.5 second manual and 700 ms fresh-order goals remain open.
