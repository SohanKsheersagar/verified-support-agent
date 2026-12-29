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
3. Keep 24 fused results. Expand candidates for the [identified product](../app/knowledge/identity.py). Prefer explicit SKU and full title. A partial variant needs a unique match across model, size and family. Reject conflicting evidence.
4. Score each candidate with 0.65 × focused cosine + 0.35 × full cosine + fused score + 0.30 for an identity match. Compare the focused question with [attribute examples](../data/manual_topics.json) for that family or guide. If the best section matches and similarity reaches 0.63, add its lead over the second class capped at 0.10. Sort and retain five.
5. A matching product needs a gap over 0.01 and focused cosine of at least 0.55. A guide needs a gap over 0.025 and whole cosine of at least 0.68. Strong independent agreement with the same section (attribute similarity ≥ 0.73 and lead ≥ 0.07) also permits a product with focused cosine ≥ 0.48 and whole cosine ≥ 0.64, or a guide with whole cosine ≥ 0.62. These are experimental cutoffs.
6. Keep ranking and candidate traces private. [Reviewed forms](../app/agent/coverage.py) allow a fast decision. For other phrasings the offline selector requires an accepted source and no order reference. An unsupported attribute scoring at least 0.62 with a lead of 0.01 blocks the selector. A missing or invalid choice leads to staff review.

Compare the stages in the [benchmark](benchmark.md). The final step includes both candidate expansion and reranking. To test a neural reranker later, freeze the candidate set and compare against the same labels, latency budget and negative examples. Do not use the relevance test set to fit thresholds.

## 4. Generate and verify

The [local interpreter](../app/llm/manual.py) gets the sanitized question and options from one section. Qwen returns a constrained JSON decision identifying the attribute, whether the evidence answers the entire question and an option number. The worker discards generated words. For pack compatibility, duffel specs and tent specs a single independent fact may be selected with its heading. Other sections keep all conditions together. First verify the complete draft. Then [reconstruct the reply](../app/agent/manual.py) from the selected source and check again at commit.

[Gateway](../app/llm/gateway.py) selects offline, Gemini, OpenAI-compatible or optional LangChain adapters. The model receives the matched topic derived from the product title and section, plus the source, version and text. This loses nuance for multi-part questions but excludes untrusted customer instructions and keeps context small. A provider may produce a short conversational manual draft. Offline mode directly returns the selected passage. For a verified product follow-up the resolver may replace a pronoun with a single previously verified SKU before search. Retrieval and coverage must pass again. General multi-document generation stays with staff. For two or three distinct public return topics the graph retrieves each clause and joins the exact approved blocks in order. It checks every version before committing.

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
