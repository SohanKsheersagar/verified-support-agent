# Retrieval and LangGraph benchmark

On the 54 answerable test questions, dense search alone ranked the correct passage first 34 times. Rank fusion raised that count to 47. Adding exact product candidates and section reranking raised it to 54. The publication gate withheld one of those 54 and all four negative cases.

## Reproduce

With the [local encoder installed](setup.md), run from the project root in a fresh process.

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

Cold first search over 758 approved passages took 5.74 s including local model loading and index construction after Python imports. The benchmark warms each path once and then measures each question sequentially, reporting nearest-rank percentiles. Each row covers 58 questions. A wrong acceptance means an unexpected source or any accepted negative.

| Split | Stage | Accepted | Withheld | Wrong accepts | Negatives withheld | Warm p50 / p95 ms |
|---|---|---:|---:|---:|---:|---:|
| Dev | Retrieval gate | 53 | 5 | 0 | 4/4 | 7.8 / 9.2 |
| Dev | LangGraph | 53 | 5 | 0 | 4/4 | 17.1 / 17.7 |
| Test | Retrieval gate | 53 | 5 | 0 | 4/4 | 7.8 / 9.9 |
| Test | LangGraph | 53 | 5 | 0 | 4/4 | 17.4 / 21.5 |

Both splits exposed the same ambiguity. “How many litres can I fit in PK-114?” could refer to the daypack or its hydration reservoir. The expected specs section ranked first on test, but confidence was insufficient to publish. PK-111 on dev ranked the wrong section first and was also withheld. A useful next test is whether a follow-up asking which capacity the customer means resolves both cases.

## What these results establish

The splits use different products but share question and document templates. These results demonstrate behavior on controlled synthetic examples. Four negatives per split cannot establish a reliable false acceptance rate. Accurate source selection alone does not prove a helpful answer. Before rollout, collect independently written questions including wrong sizes, incomplete product names, mixed intents and multiple languages. Blind-review answers, freeze release thresholds and repeat measurements under concurrent load on deployment hardware.
