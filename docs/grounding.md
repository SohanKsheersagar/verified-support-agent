# Claim grounding experiment

Keep NLI in shadow mode. A local test of 30 manually written synthetic claims produced 24 correct three-way classifications. Four unsupported sentences received an entailment label. The quantity check caught two of them. The remaining mistakes included treating used items as returnable under an unused-only policy and inferring a lost package from a denied refund.

## Offline CPU results

Each of ten fictional support passages has one contradiction, one entailment and one neutral assertion. Each row counts the predicted labels for ten known claims. The final column counts claims that received entailment and passed the quantity check.

| Expected | Contradiction | Entailment | Neutral | Supported after quantity check |
|---|---:|---:|---:|---:|
| Contradiction | 7 | 3 | 0 | 1 |
| Entailment | 0 | 10 | 0 | 10 |
| Neutral | 2 | 1 | 7 | 1 |

Warm p50 and p95 per three-sentence draft were 16.7 and 26.1 ms in one local run. This small diagnostic set excludes real customer data, multilingual questions, long documents and generated conversations. Scores are uncalibrated softmax values. A larger blind evaluation is needed before considering any change in authority.

## Behavior

The [diagnostic](../app/agent/grounding.py) checks the pinned model label order, pairs each sentence with the entire supplied passage and returns the top label plus all three scores. It skips empty inputs, more than eight claims, inputs over 2,000 characters and pairs needing truncation. A deterministic check compares quantities, including selected units, SKUs and currency symbols. It caught a change from 2 L to 2 ml and a change from 540 g to 540 kg.

Sentence boundaries approximate claims. Multiple assertions within a sentence can hide contradictions. The quantity check cannot bind each value to the right entity, recognize every unit, reconcile conversions or detect omitted conditions. Treat all diagnostic outputs as staff-only. Existing publication rules continue to require exact evidence.

## Reproduction

Complete [local setup](setup.md) including the evaluation dependencies. Cache the public model once while online. The code pins cross-encoder/nli-MiniLM2-L6-H768 at b95119ce93d3e065de6214e38cd4a97b0f2f2c6d.

```sh
.venv/bin/python -c 'from huggingface_hub import snapshot_download; from app.agent.grounding import MODEL, REVISION; snapshot_download(MODEL, revision=REVISION, allow_patterns=["*.json","*.txt","model.safetensors"])'
HF_HUB_OFFLINE=1 .venv/bin/python -m evals.grounding
.venv/bin/python -m unittest tests.test_grounding
```

The [runner](../evals/grounding.py) prints mistakes and the confusion matrix. Unit tests mock inference to verify bounds and numeric disagreement without downloading weights.
