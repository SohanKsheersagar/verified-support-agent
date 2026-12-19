# Starting with no historical tickets

A golden case is a question with an independently specified expected decision, supporting article where relevant and permitted response. It is a test, not an example to feed to Gemini. The initial labels are author-written proposals awaiting a second reviewer.

## Data and workflow

1. Define facts first in [fictional policies](../data/articles.json). Index only approved public knowledge. Exclude customers, questions used for evaluation, labels and expected answers from retrieval.
2. Create [synthetic customers](../data/customers.csv). Give each customer one split. A prior case ID links follow-ups in the same thread. Rows without a prior ID start fresh.
3. Use [development](../evals/dev.csv) to design rules and prompts. Use [validation](../evals/validation.csv) to compare candidate versions and tune thresholds. Freeze the candidate before running [test](../evals/test.csv). Customer IDs are separate. Some canonical FAQs intentionally recur. This small suite measures regression behavior, not independent generalization.
4. The runner passes only the question, customer context, retrieved IDs and prior disposition to the policy. It compares outputs with separate labels and [golden answers](../evals/golden_answers.json). Never automatically overwrite expected results with system output.
5. For the next round, have a different reviewer create unseen scenarios and label them before seeing outputs. Include paraphrases, mixed intents, missing information, typos, multilingual speech, background noise, conflicting evidence, alternate amounts and multiple accounts. Separate scenario families and customers across splits. If tuning uses a failed test, move it into regression coverage and replace it with a fresh blind case.
6. After privacy approval, sample consented real conversations in a controlled environment. Redact identifying details and secrets. Have staff label expected outcomes and resolve disagreements. Keep a later time window and separate customers for a blind test. Compare synthetic and real metrics separately. Run silently alongside human decisions before permitting any automatic topic. No real tickets or audio in the free-tier demo.
7. Fine-tuning is optional. First fix missing knowledge, routing and retrieval. Only consider training if repeated errors persist and enough reviewed examples exist. Keep training separate from validation and blind testing.

## Retrieval baseline

Local BAAI/bge-small-en-v1.5, revision 5c38ec7c405ec4b44b94cc5a9bb96e735b38267a. Encode title and answer together without a prefix. Prefix each query with `Represent this sentence for searching relevant passages: ` including the final space. Normalize 384-dimensional vectors. Rank by dot product, equivalent to cosine similarity here. Take the top three. The offline benchmark scores all queries including review cases to evaluate retrieval independently. Production should route sensitive inputs before retrieval.

For larger articles split by policy section, keeping exclusions with their rule. Persist article ID, audience, content version and encoder revision in PostgreSQL with pgvector. Reindex on encoder changes. Gemini 3.5 Flash-Lite will draft from retrieved evidence. It does not generate the embeddings.

## Run from support

Python 3.12 is the baseline. The default evaluation uses the full catalog to isolate policy behavior. For actual retrieval install the packages in requirements-eval.txt and cache the exact model revision first.

```sh
python3 -m unittest
python3 -m evals.run dev
python3 -m evals.run validation
python3 -m evals.run test
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-eval.txt
.venv/bin/python -c 'from huggingface_hub import snapshot_download; from app.retrieval import MODEL, REVISION; snapshot_download(MODEL, revision=REVISION, allow_patterns=["*.json","*.txt","model.safetensors"])'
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

Only 15 questions have reference articles. Four separate unit tests cover altered drafts, irrelevant evidence, escalation priority and unknown inputs. CLI time includes setup and is unsuitable for customer latency. Later report p50/p95 by stage, escalation recall, false sends, unnecessary review rate, claim support and transcription errors on amounts. Require zero unsafe sends and zero missed urgent cases on the release suite. Also verify that approved questions get answered to prevent an always-review policy from passing.
