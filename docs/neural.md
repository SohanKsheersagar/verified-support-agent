# Should we replace the manual reranker?

Keep the feature reranker for automatic replies. In the v8 run it ranked the correct section first on all 54 standard and 24 challenge questions. MiniLM missed three and two respectively. Both approaches retrieved every target within the first five. These synthetic cases informed development. Repeat the comparison on independent customer phrasing before making a production decision.

## Controlled offline comparison

The [runner](../evals/neural.py) asks the hybrid retriever for all 24–26 candidates after rank fusion and product expansion. Each scorer receives the same IDs. The target appeared somewhere in every pool. The feature method uses the live ranking. MiniLM scores each question paired with a title and complete passage. It ranks raw scores in descending order with ID-based tie breaking. No labels enter scoring.

| Dataset | Ranker | Top 1 | Recall@5 | MRR@5 |
|---|---|---:|---:|---:|
| Generated test | Feature | 54/54 | 54/54 | 1.000 |
| Generated test | MiniLM | 51/54 | 54/54 | 0.972 |
| Independent synthetic challenge | Feature | 24/24 | 24/24 | 1.000 |
| Independent synthetic challenge | MiniLM | 22/24 | 24/24 | 0.958 |

| Warm CPU measurements | Search including feature ranker p50 / p95 | Extra MiniLM scoring p50 / p95 |
|---|---:|---:|
| Generated test | 16.4 / 21.5 ms | 90.3 / 114.5 ms |
| Independent synthetic challenge | 16.6 / 20.0 ms | 90.8 / 111.1 ms |

Timings cover one sequential run with one warmup query. A separate local language model evaluation was running on the same machine. Model loading and index creation are excluded. MiniLM adds a full scoring pass over the retrieved candidates. These timings do not isolate the cost of replacing the feature scoring formula.

Only positive cases with one expected section enter this comparison. The [retrieval benchmark](benchmark.md) covers acceptance and abstention separately. The sample is small, synthetic and English-only. The results measure passage ranking before publication checks. They cannot certify generated answer quality or establish safe neural thresholds. No runtime routing or approval logic uses these scores.

## Reproduce

Follow [local setup](setup.md) to install evaluation dependencies and cache BGE. Download the pinned public reranker once while online, then evaluate locally.

```sh
.venv/bin/python -c 'from huggingface_hub import snapshot_download; from evals.neural import MODEL, REVISION; snapshot_download(MODEL, revision=REVISION, allow_patterns=["*.json","*.txt","model.safetensors"])'
HF_HUB_OFFLINE=1 .venv/bin/python -m evals.neural
```

The model is cross-encoder/ms-marco-MiniLM-L-6-v2 at revision 233902d25c440f23af6f7d6e94d2946bac0bee0a. Keep the [generated test](../evals/retrieval.jsonl) and [challenge set](../evals/challenge.jsonl) separate when reporting results.
