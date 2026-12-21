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

Local BAAI/bge-small-en-v1.5, revision 5c38ec7c405ec4b44b94cc5a9bb96e735b38267a. Encode title and answer together without a prefix. Prefix each query with `Represent this sentence for searching relevant passages: ` including the final space. Normalize 384-dimensional vectors. Rank by dot product, equivalent to cosine similarity here. Take the top three. The offline benchmark scores all queries including review cases to evaluate retrieval independently. Production should route sensitive inputs before retrieval.

For larger articles split by policy section, keeping exclusions with their rule. Persist article ID, audience, content version and encoder revision in PostgreSQL with pgvector. Reindex on encoder changes. The configured drafting provider is independent of the embedding model.

## Run from support

Complete [local setup](setup.md) first, including the BGE download. Both modes require BGE for semantic routing. The default run uses the full catalog for evidence. Adding --embeddings measures top-three retrieval separately. [Intent examples](../data/intent_examples.json) are loaded independently of evaluation labels. Existing examples have been seen during development. Use new blind cases to estimate performance.

```sh
.venv/bin/python -m unittest
.venv/bin/python -m evals.run dev --embeddings
.venv/bin/python -m evals.run validation --embeddings
.venv/bin/python -m evals.run test --embeddings
```

## Baseline scorecard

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

The gates replay 32 routing cases and [both owner decisions](review.md). Minimum Recall@5 counts are 54/54 on templated test positives, 22/24 on challenges and 12/12 on the audit. Unexpected publication or stale reviewed evidence fails the run. Always inspect send counts alongside these checks. A conservative system can meet the retrieval thresholds while referring most cases to staff.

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
