# Retrieval and LangGraph benchmark

On the 54 answerable test questions, dense search alone ranked the correct passage first 34 times. Rank fusion raised that count to 47. Adding exact product candidates and section reranking raised it to 54. The retrieval gate withheld one of those 54 and all four negative cases. The stricter publication policy released two answers per split.

## Reproduce

With the [local encoder and reader installed](setup.md), run from the project root in a fresh process.

```sh
HF_HUB_OFFLINE=1 .venv/bin/python -m evals.benchmark
```

The [runner](../evals/benchmark.py) reads [116 labels](../evals/retrieval.jsonl) and enables AUTO_REPLY and AUTO_MANUALS inside an isolated offline process. It makes two independent calls per question. The first runs retrieval. The second invokes the LangGraph engine with an unowned thread and standard tier. It checks the source on the proposed published response. The run skips API authentication, queueing, SQL publication checks, voice and hosted generation.

Each positive has one expected document and section ID. Top 1 requires an exact ID match. Recall@5 counts appearances in the first five results. MRR@5 averages reciprocal rank with zero for misses. The ranking table includes all positives before applying thresholds.

| Split | Stage | Top 1 | Recall@5 | MRR@5 |
|---|---|---:|---:|---:|
| Dev | BM25 | 32/54 | 48/54 | 0.722 |
| Dev | Dense | 36/54 | 45/54 | 0.737 |
| Dev | Reciprocal rank fusion | 49/54 | 52/54 | 0.925 |
| Dev | Final | 53/54 | 54/54 | 0.991 |
| Test | BM25 | 33/54 | 49/54 | 0.738 |
| Test | Dense | 34/54 | 39/54 | 0.667 |
| Test | Reciprocal rank fusion | 47/54 | 51/54 | 0.898 |
| Test | Final | 54/54 | 54/54 | 1.000 |

The final stage expands candidates by product identity and scores focused section similarity, whole passage similarity, reciprocal rank and exact identity. The gain over fusion includes both candidate expansion and scoring. Isolating each feature would require further ablations.

## Decisions and latency

Cold local retrieval took 11.52 seconds during the deployment run. Each templated split contains 54 positives and four negatives. The retrieval gate decides whether a passage can proceed. The LangGraph row measures the stricter publication proposal. Timing excludes queue wait and network delivery. The diagnostic reader was enabled.

| Split | Stage | Accepted | Withheld | Wrong accepts | Negatives withheld | p50 / p95 ms |
|---|---|---:|---:|---:|---:|---:|
| Dev | Retrieval gate | 53 | 5 | 0 | 4/4 | 8.8 / 16.9 |
| Dev | LangGraph | 2 | 56 | 0 | 4/4 | 30.3 / 730.9 |
| Test | Retrieval gate | 53 | 5 | 0 | 4/4 | 8.7 / 12.8 |
| Test | LangGraph | 2 | 56 | 0 | 4/4 | 27.5 / 61.6 |

For PK-114 the correct product specs ranked first but the gap to hydration compatibility was too small. The question about liters could refer to either capacity. A future clarification should ask the customer which they mean.

## Separately authored challenges and audit

Two separate agents wrote [40 challenges](../evals/challenge.jsonl) and [24 audit questions](../evals/audit.jsonl) using public product facts, without inspecting retrieval code or prior cases. Neither set comes from real customers. The first set informed the reader threshold. The second was authored afterward to test that change. Both are now known regression data.

~~~sh
HF_HUB_OFFLINE=1 .venv/bin/python -m evals.challenge
HF_HUB_OFFLINE=1 .venv/bin/python -m evals.challenge --audit
~~~

| Set | Positive / negative | Final top one | Recall@5 | MRR@5 | Incorrect retrieval accepts | Reader suggestions / wrong | Automatic replies |
|---|---|---|---|---:|---:|---|---:|
| Challenge | 24 / 16 | 21/24 | 22/24 | 0.885 | 8 | 4 / 0 | 0/40 |
| Audit | 12 / 12 | 10/12 | 12/12 | 0.903 | 8 | 4 / 3 | 0/24 |

Before the coverage check, the graph accepted seven challenge negatives. A local extractive QA model measured the gap between the best span of up to 48 tokens and the no-answer score. A threshold of eight appeared promising on the challenge set. On the audit it suggested three unsupported answers including a daypack's empty weight in response to a question about maximum load. The score now appears only as a diagnostic. The graph can publish a manual response automatically only for a reviewed complete question form with matching evidence. This held every independent example, including all 36 answerable questions.

The audit also showed that fusion alone ranked 11 of 12 positives first and the final stage ranked 10. A trained [cross-encoder](neural.md) had mixed results in the earlier comparison. There is no basis for claiming general improvement on real tickets. Do not claim production accuracy or automatic resolution from these figures. Collect human-written holdouts and score actual answer completeness, false sends, escalation recall and coverage together.
