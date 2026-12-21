# Retrieval architecture and integration contracts

Read the [system specification](../SPEC.md) for the full workflow. This component answers product and troubleshooting questions from manuals. The [commerce adapter](commerce.md) handles live customer facts. Source projects supplied design references only. The system runs without sibling imports, accounts or databases.

## Worked example

A customer asks “Which cover fits PK-101 in a downpour?” The local intent classifier finds no higher-priority account or safety route. LangGraph sends the question to manuals. The search stage recognizes the SKU. It compares “Which cover fits in a downpour?” against the subject of each section and compares the complete question against whole passages. Exact identity keeps nearby products from winning solely on similar wording.

The top passage is PK-101#compatibility. It identifies the fictional Trail daypack Alder 12, the compatible Cloud C12 series and the 1 L hydration sleeve. The graph gives the drafting adapter one complete passage. The checker compares the proposed reply to that version. The worker reopens the approved source before committing. The browser renders the reply and a link to /articles/PK-101%23compatibility. The encoded hash keeps the section identifier in the server request.

Now ask about PK-999. No active manual matches that code. Search can still find similar packs, but the gate rejects the substitution. Staff see the candidates. The customer receives a handoff.

## 1. Ingest and approve

| Artifact | Role |
|---|---|
| [Product generator](../evals/product_fixtures.py) | Defines families, variants, attributes, accessory rules and care instructions |
| [Corpus builder](../evals/build_corpus.py) | Materializes parent documents, guides, exclusion controls and separate labels |
| [Approved source](../data/knowledge.jsonl) | One JSON object per document with ID, title, category, visibility, status and named sections |
| [Passage loader](../app/knowledge/passages.py) | Checks the file digest, filters active public documents, validates unique nonempty sections and hashes their content |
| [Relevance judgments](../evals/retrieval.jsonl) | Separate split, question and expected section or null. Only the evaluation command reads the labels. |

Each product has specs, compatibility and care sections. Guides use instructions. Each short section keeps the entity and conditions together. Sliding windows would duplicate nearly identical variants and risk separating item codes from qualifications. The ID joins the parent and section. The version binds title and text. An inactive document and an internal inspection record test exclusion before indexing. A missing or altered corpus returns no usable evidence.

## 2. Build the local indexes

[Hybrid search](../app/knowledge/hybrid.py) builds a CPU index lazily per worker. Its cache key includes the approved digest, BGE model ID and pinned revision. The first query pays model loading and embedding costs. Warm the worker before a demonstration if cold latency matters.

- **Lexical search.** [BM25 postings](../app/knowledge/ranking.py) preserve hyphenated codes. Term frequency saturates with k1 = 1.2 and document length normalization uses b = 0.75. Rare tokens help separate similar variants.
- **Dense search.** BAAI/bge-small-en-v1.5 encodes 384-dimensional normalized vectors. Cosine comparisons use dot products. The query carries the BGE search prefix. Documents include the standalone passage, with titles added for guides.
- **Focused search.** A second representation removes the repeated product heading and includes the section name. The corresponding query omits recognized IDs or full titles. This helps distinguish a capacity question from an accessory question for the same item.

Two float32 matrices for 758 sections occupy about 2.2 MiB before indexes and model weights. Exhaustive comparison is feasible here. The [persistent manual index](../app/knowledge/manual_index.py) supports both whole and focused embeddings. The separate [FAQ index](../app/knowledge/index.py) uses its own switch. See [backend results and cache boundaries](operations.md).

## 3. Retrieve, combine, rerank

1. Retrieve up to 40 candidate sections from each of BM25 and full-vector search.
2. Fuse ranks using the sum of 1 / (60 + one-based rank) over lists containing the candidate. Rank fusion avoids assuming that BM25 and cosine scores use the same scale.
3. Keep 24 fused results. Add all sections of products identified by exact SKU or full catalog title. This recovers variants lost during the initial cut.
4. Compute a second score using 0.65 × focused cosine + 0.35 × full cosine + fused score + 0.30 for exact entity match. Sort by score and retain five. This is a feature-based reranker. It has no trained cross-encoder.
5. Compute the gap between first and second place. For a product require exactly one identified entity, matching top identity, focused cosine ≥ 0.55 and gap > 0.01. Without a recognized entity, only a guide can pass, with whole cosine ≥ 0.68 and gap > 0.025. These are experimental thresholds, not probabilities.
6. Return a structured result with accepted, hits, dense, lexical and fused lists. For a successful search include gap and corpus digest. Keep the top candidates in the staff trace. Send just the selected passage to draft. The separate [question coverage check](../app/agent/context.py) allows automatic sending only for reviewed complete forms. Staff compare up to three live passages on other turns.

Compare the stages in the [benchmark](benchmark.md). The final step includes both candidate expansion and reranking. To test a neural reranker later, freeze the candidate set and compare against the same labels, latency budget and negative examples. Do not use the relevance test set to fit thresholds.

## 4. Generate and verify

[Gateway](../app/llm/gateway.py) selects offline, Gemini, OpenAI-compatible or optional LangChain adapters. The model receives the matched topic derived from the product title and section, plus the source, version and text. This loses nuance for multi-part questions but excludes untrusted customer instructions and keeps context small. A provider may produce a short conversational manual draft. Offline mode directly returns the selected passage. Multi-document synthesis and conversation-dependent product resolution remain outside automatic sending.

The [proposal contract](../app/contracts.py) rejects unexpected fields, non-boolean answerability, oversized text and invalid versions. A missing source, changed quote or altered draft fails the publication gate. Staff see validly structured paraphrases for review. Exact wording alone cannot prove relevance. The ranker, policy and final evidence checks are separate safeguards.

## 5. Monitor and troubleshoot

| Symptom | First checks |
|---|---|
| No results for any manual | Confirm the approved digest, UTF-8 data, cached encoder revision and worker environment |
| Similar SKU instead of correct SKU | Inspect extracted identity, lexical list, full-vector list, fused shortlist and exact-match expansion |
| Correct product, wrong section | Compare topic and whole similarity and measure the top-two margin |
| Retrieved but held | Inspect accepted, draft verification, AUTO_REPLY, AUTO_MANUALS and thread ownership |
| Accepted by graph but held at commit | Check version changes, lease, thread ownership and revision |
| Staff cannot publish | Check reviewer role, stale revisions, sensitive content and pending turns before releasing a thread |

The staff console exposes queue counts, heartbeat, search and abstention totals, verification and per-turn details. Optional [OpenTelemetry HTTP export](https://opentelemetry.io/docs/languages/python/exporters/) can send minimal spans to a collector or a [Langfuse OTLP endpoint](https://langfuse.com/integrations/native/opentelemetry). Local SQL remains authoritative for publication and review.

## 6. Investigation planner

The [route node](../app/agent/engine.py) passes the semantic decisions to [planning](../app/agent/planner.py). LangGraph revisits the [store node](../app/agent/plan_execution.py) for each read. A plan can grow in response to a failed settlement. The worker reruns reads under the authenticated owner and compares results before sending. The ticket timeline distinguishes saved checks from live order records. Public manual search stays local for mixed order and product cases. No private tool output enters an LLM prompt. See [the workflow and limits](../SPEC.md#10-planning-investigations-across-tools).
