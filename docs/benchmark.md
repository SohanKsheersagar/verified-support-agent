# Retrieval and LangGraph benchmark

On the 54 answerable test questions, dense search alone ranked the correct passage first 34 times. Rank fusion raised that count to 47. Adding exact product candidates and section reranking raised it to 54. The retrieval gate accepted all 54 and withheld all four negative cases. With the local manual model disabled, the stricter publication policy released eight answers per split.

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
| Dev | Final | 54/54 | 54/54 | 1.000 |
| Test | BM25 | 33/54 | 49/54 | 0.738 |
| Test | Dense | 34/54 | 39/54 | 0.667 |
| Test | Reciprocal rank fusion | 47/54 | 51/54 | 0.898 |
| Test | Final | 54/54 | 54/54 | 1.000 |

The final stage expands candidates by product identity and scores focused section similarity, whole passage similarity, reciprocal rank, product identity and semantic agreement on the requested attribute. The gain over fusion includes both candidate expansion and scoring. Isolating each feature would require further ablations.

## Decisions and latency

Cold local retrieval took 11.19 seconds in the local v8 run while a separate model evaluation was active. Each templated split contains 54 positives and four negatives. The retrieval gate decides whether a passage can proceed. The LangGraph row measures the stricter publication proposal. Timing excludes queue wait and network delivery. The diagnostic reader was enabled.

| Split | Stage | Accepted | Withheld | Wrong accepts | Negatives withheld | p50 / p95 ms |
|---|---|---:|---:|---:|---:|---:|
| Dev | Retrieval gate | 54 | 4 | 0 | 4/4 | 14.5 / 17.7 |
| Dev | LangGraph | 8 | 50 | 0 | 4/4 | 32.0 / 40.2 |
| Test | Retrieval gate | 54 | 4 | 0 | 4/4 | 15.8 / 20.5 |
| Test | LangGraph | 8 | 50 | 0 | 4/4 | 33.7 / 43.8 |

## Historical v7 challenges and audit

Two separate agents wrote [40 challenges](../evals/challenge.jsonl) and [24 audit questions](../evals/audit.jsonl) using public product facts, without inspecting retrieval code or prior cases. Neither set comes from real customers. The first set informed the reader threshold. The second was authored afterward to test that change. Both are now known regression data.

~~~sh
HF_HUB_OFFLINE=1 .venv/bin/python -m evals.challenge
HF_HUB_OFFLINE=1 .venv/bin/python -m evals.challenge --audit
~~~

| Set | Positive / negative | Final top one | Recall@5 | MRR@5 | Incorrect retrieval accepts | Reader suggestions / wrong | Automatic replies |
|---|---|---|---|---:|---:|---|---:|
| Challenge | 24 / 16 | 21/24 | 22/24 | 0.885 | 8 | 4 / 0 | 0/40 |
| Audit | 12 / 12 | 10/12 | 12/12 | 0.903 | 8 | 4 / 3 | 0/24 |

Before the coverage check, the graph accepted seven challenge negatives. A local extractive QA model measured the gap between the best span of up to 48 tokens and the no-answer score. A threshold of eight appeared promising on the challenge set. On the audit it suggested three unsupported answers including a daypack's empty weight in response to a question about maximum load. The score now appears only as a diagnostic. The v7 graph could publish automatically only for a reviewed complete question form with matching evidence. This held every independent example, including all 36 answerable questions.

The audit also showed that fusion alone ranked 11 of 12 positives first and the final stage ranked 10. A trained [cross-encoder](neural.md) had mixed results in the earlier comparison. There is no basis for claiming general improvement on real tickets. Do not claim production accuracy or automatic resolution from these figures. Collect human-written holdouts and score actual answer completeness, false sends, escalation recall and coverage together.

## Where answerable manual questions stop in v7

This offline replay used the settings in [evals.ci](../evals/ci.py) and counted the first point where each positive failed. The graph proposed a reply only for the last column. Each row sums to its answerable count.

| Answerable set | Wrong section ranked first | Correct first, rejected by retrieval | Correct and accepted, held by coverage | Published |
|---|---:|---:|---:|---:|
| Templated test (54) | 0 | 1 | 45 | 8 |
| Challenge and audit (36) | 5 | 13 | 18 | 0 |

For FL-107 the correct care passage explicitly warns against fabric softener. The [coverage check](../app/agent/coverage.py) missed a conversational paraphrase asking whether to add some. Retrieval accepted the same passage for a question about spin speed, a detail the manual omits. Across the two harder sets retrieval accepted 16 of 28 unsupported questions. The graph withheld all 28. Keep those cases as negative controls when testing semantic question interpretation, product identification and evidence checks.

## Local manual decisions in v8

On 29 December 2026 the [local evaluation](../evals/manual_quality.py) used the pinned Qwen3-4B-Instruct-2507 Q4_K_M model and the [policy gates](policy.md). Retrieval ranked the expected section first for every positive. Ten answerable requests still went to staff. Four stopped at retrieval confidence and six at interpretation. Every negative was held.

| Questions | Correct replies / answerable | Unsupported or conflicting requests held | Wrong releases |
|---|---:|---:|---:|
| Templated test | 51/54 | 4/4 | 0 |
| Challenge | 21/24 | 16/16 | 0 |
| Audit | 12/12 | 12/12 | 0 |
| [First new group](../evals/manual_blind.jsonl) | 14/16 | 14/14 | 0 |
| [Second new group](../evals/manual_holdout.jsonl) | 9/10 | 10/10 | 0 |
| [Final validation](../evals/manual_validation.jsonl) | 9/10 | 10/10 | 0 |
| **Total** | **116/126** | **66/66** | **0** |

The three new groups were authored sequentially by separate coding agents using public synthetic facts. On the first group the initial model answered 11/16 and missed a cancellation request bundled with tent dimensions. A subsequent run incorrectly answered three questions across the audit and first group about separating zipper teeth, insole thickness and an attempt to override the manual. On the second group the first run answered 9/10 but supplied a hood model when asked for the snap count. We added semantic distinctions and policy checks. The table shows reruns for those groups. Only the last 20 cases were fresh for the final single-question evaluation. None of the new groups has independent human adjudication.

The scorer requires the right source, its current version, verified evidence and exact approved text. Required fact checks distinguish allowed excerpts. This measures coverage on synthetic questions, with no external retrieval or generated reply prose. It cannot establish production accuracy. The remaining misses include indirect cleaning requests and replacement lace lengths. Record new adjudicated examples before changing thresholds.

On the 46 standard test turns that invoked Qwen, median graph time was 1781 ms and p95 was 2026 ms. The full conservative test run above mixes answered and withheld turns and excludes Qwen. Timings varied with concurrent evaluation work. See [browser measurements](evaluations.md) for the customer-facing speech path.
