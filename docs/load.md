# Queue concurrency and recovery

Run from the repository root after [local model setup](setup.md).

```sh
HF_HUB_OFFLINE=1 LLM_PROVIDER=offline SUPPORT_OTEL=false .venv/bin/python -m evals.load
```

The [harness](../evals/load.py) creates a temporary SQLite database and runs the application’s SQL lease, LangGraph evaluation and publication code. It disables external providers, pgvector and telemetry. It uses a test-only database trigger to count every write that sets a turn to published, even if a later update would hide it. Any failed assertion stops the run.

## Recovery check

A worker claims a manual question and leaves the job unfinished. A second claim must fail while the lease is live. The harness moves the lease deadline into the past and checks that the next claim receives a different token and records a second attempt. The old worker then tries to send the job to review during recovery and again after publication.

The run produced one publication, one decision revision, two attempts, no outstanding lease and unchanged thread ownership. The deadline adjustment simulates an abandoned claim without waiting for the full lease duration or killing a process.

## Local burst result

The recovery case warms the model and index. Four threads then drain a preloaded queue of 80 independent conversations, half asking the same PK-101 cover question and half asking the approved RET-1 FAQ. All four threads must hold distinct initial claims before evaluation proceeds. Each thread runs the normal worker loop until the queue is empty.

| Measurement | One local run |
|---|---:|
| Claims per worker | 19, 21, 20, 20 |
| Published once with expected source | 80 of 80 |
| Duplicate publications | 0 |
| Queue drain time | 0.987 s |
| Drain throughput | 81.0 turns/s |
| Queue-to-decision p50 | 489.1 ms |
| Queue-to-decision p95 | 941.2 ms |

Throughput covers the interval from launching the thread pool through all workers exiting. Latency uses the persisted creation and finish timestamps, including queue wait. The finish timestamp precedes the transaction commit. The harness checks that every job was claimed once, published once and matched the expected source, with no retries in the burst.

These measurements cover one warm, offline, single-process workload. Publication means a stored customer-visible reply. Network delivery, HTTP latency, concurrent processes, live generation, voice and remote side effects require separate tests. A sustained capacity estimate also needs varied arrival rates and repeated runs on the target hardware.

## PostgreSQL and pgvector run

A separate experiment used PostgreSQL 16 with pgvector and an indexed manual corpus. Set BENCHMARK_DATABASE_URL to a disposable, dedicated database with the public manual index built as described in [operations](operations.md). Run `.venv/bin/python -m evals.pg_load`. The harness creates a unique schema, runs the same recovery and concurrency assertions and drops that test schema on completion. Never point this benchmark at a production database.

Four worker threads claimed 18, 23, 23 and 16 turns. The run published 80 unique expected replies in 1.339 seconds, or 59.8 turns per second. Queue-to-decision p50 was 744.1 ms and p95 was 1,277.5 ms. One expired job was recovered and two stale completions discarded. This is a short local database exercise, with no actual carrier or payment side effects.
