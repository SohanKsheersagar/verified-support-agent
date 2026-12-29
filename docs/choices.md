# Support architecture and tradeoffs

## What runs today

`python -m app.demo` starts the local demo. It initializes the selected database, reads nine fictional customers from [customers.csv](../data/customers.csv), creates missing accounts and one admin, and prints newly generated passwords once. Existing credentials and conversations stay in place. The launcher starts a separate [worker](../app/worker.py) and serves [FastAPI](../app/main.py) on 127.0.0.1 port 8000. Ctrl+C stops both processes.

| Input | Purpose | Used at runtime? |
|---|---|---|
| [Customers](../data/customers.csv) | Fictional account names, IDs and tiers | During seeding only. The worker never receives the split label. |
| [Articles](../data/articles.json) and [approved hashes](../data/approved.json) | Source of facts and permitted automatic responses | Yes. Any content change invalidates the matching approval. |
| [Manuals](../data/knowledge.jsonl) | Product specifications, care, compatibility and guides | Yes. Only approved public active sections enter retrieval. |
| [Intent examples](../data/intent_examples.json) | Reference sentences for urgency, payment, clarification and other requests | Yes. The worker embeds them once and reuses the vectors. No model weights change. |
| [Manual attributes](../data/manual_topics.json) | Full questions about documented and missing attributes by product family | Yes. Used for semantic ranking and abstention. |
| [Evaluation sets](../evals/) | Expected routes, approved answers and speech samples | Only when tests are run. Never included in prompts or indexed as knowledge. |

LangGraph orchestrates the [bounded workflow](../SPEC.md). FastAPI serves HTTP. A SQL queue handles retries and leases. The worker calls [evaluate](../app/agent/engine.py). LangChain is optional for drafting. Approved product sections, fourteen FAQs and [scoped store reads](commerce.md) can reach customers automatically. Only separate authenticated commands change request records.

## How to choose the components

A customer asks “Why did I pay twice?” Intent classification decides whether to flag it. Retrieval finds relevant policy. A language model can compose a response. Verification checks the claims. Staff have the authority to resolve the charge. No one model performs all five functions reliably.

| Decision | Options and tradeoffs | Recommended here |
|---|---|---|
| Intent and urgency | Keyword rules are cheap and inspectable but brittle with paraphrases and negation. Sentence embeddings support new wording without training but can confuse related intents. A supervised classifier needs labeled examples and maintenance. An LLM handles richer context but adds latency and variability. | Compare full messages to labeled examples locally. Send uncertainty to staff. Never use similarity alone to authorize a reply. |
| Finding evidence | A direct FAQ lookup is fast and precise for known questions. BM25 is useful for exact product codes. Vector search finds related wording but can miss identifiers. Hybrid retrieval plus [reranking](https://www.sbert.net/examples/sentence_transformer/applications/retrieve_rerank/README.html) can improve relevance at the cost of more indexing and inference. | Keep approved blocks and local vector search. Use [hybrid search](integration.md) for manuals. See [measured results](benchmark.md). |
| RAG | Retrieval-augmented generation supplies retrieved facts to a generator. It supports changing policies without retraining. Poor sources or irrelevant passages can still produce incorrect answers. | Offline mode returns approved text directly. Provider mode supplies one approved article to a model and still requires the exact approved block. Broader paraphrasing stays out of automatic publication. |
| Drafting | Templates are fast and predictable. Hosted LLMs can handle richer phrasing but send content outside the machine and may incur charges. A local LLM keeps inference local at the cost of memory, model management and latency. | Start offline. Use the local selector for novel manual questions. Keep complete reviewed forms fast. Compare providers using the same cases before expanding to staff-only drafts. |
| Verification | Exact evidence matching rejects altered numbers and conditions but also rejects valid paraphrases. [Natural language inference](https://huggingface.co/cross-encoder/nli-MiniLM2-L6-H768) (NLI) scores whether evidence entails, contradicts or is neutral toward a claim. It can misread numbers or exceptions. An LLM judge can explain a failure but may share generator errors. | Keep exact publication checks. [Shadow NLI](grounding.md) and numeric checks still missed two unsupported claims. Keep NLI advisory. See the [neural reranking comparison](neural.md). |
| Language | [BGE small English](https://huggingface.co/BAAI/bge-small-en-v1.5) is already cached and lightweight. [Multilingual E5 small](https://huggingface.co/intfloat/multilingual-e5-small) is a candidate for Hindi and code-switching. Different encoders require their own prefixes, indexes and threshold calibration. | Benchmark both on accurate transcripts first. Then evaluate recordings separately. Embeddings cannot recover missing words reliably. |
| Workflow | Plain Python is easy to follow for a fixed sequence. [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview) provides graph execution and checkpointing but requires integrating its state with the existing queue. A free-form tool loop introduces additional authorization and replay risks. | Use LangGraph for orchestration and review interrupts within each leased turn. Review authority must stay outside generated text. |
| Learning from tickets | Few-shot examples are easy to update but consume context. Fine-tuning can improve repeated task patterns but needs reviewed data, an independent test set and new training runs. | Label real cases after privacy review. Keep volatile policy facts in the knowledge base. |

## Switching the drafting provider

Set one profile in the ignored .env file and restart the worker. No provider calls occur in offline mode. Never paste credentials into tracked files. The existing local Gemini key stays in GEMINI_API_KEY.

| Profile | Configuration | Contract |
|---|---|---|
| Offline | `LLM_PROVIDER=offline` | Direct approved answer. No model, endpoint or credential required. |
| [Gemini](https://ai.google.dev/gemini-api/docs/text-generation) | `LLM_PROVIDER=gemini`, `LLM_MODEL=gemini-3.5-flash-lite`, `GEMINI_API_KEY` | Native generateContent. The model name is configurable. Confirm access and free-tier eligibility first. |
| [OpenAI-compatible Chat Completions](https://platform.openai.com/docs/api-reference/chat/create) | `LLM_PROVIDER=openai_compatible`, `LLM_BASE_URL=https://api.openai.com/v1`, `LLM_MODEL`, `LLM_API_KEY` | The adapter appends /chat/completions. Use a provider-specific key for the selected endpoint. Remote URLs must use HTTPS. |
| [Local Ollama](https://docs.ollama.com/api/openai-compatibility) | `LLM_PROVIDER=openai_compatible`, `LLM_BASE_URL=http://127.0.0.1:11434/v1`, `LLM_MODEL` set to an installed model, `LLM_API_KEY=` | Requires a running local server and a model that reliably returns JSON. No Gemini key is forwarded. |

For another native API, implement request(model, prompt) and parse(body) alongside the [adapters](../app/llm/), register it in [gateway.py](../app/llm/gateway.py), and add contract tests. The parser returns text and optional usage. The gateway parses JSON, then [verification](../app/agent/verification.py) checks source, version, quote, full draft and relevance. Provider failures cannot trigger a switch to a paid service. Unknown configuration and unsupported answers go to staff. Transient failures use bounded queue retries.

## Evidence needed before expanding automation

Track missed urgent requests, unnecessary escalations, unsafe sends and latency by language and channel. Include ambiguous questions, mixed intents, negated charges, new accents and speech errors. The current examples are synthetic regressions that the developers have seen. They do not estimate real-world accuracy. Compare candidate systems on a new independently labeled set with the same questions, data access and publication rules.

## Provider and workflow decision for commerce

The existing SQL worker owns retries and publication. Read facts from the store and calculate eligibility locally. The optional drafting provider only sees one approved question, answer, source and version. An earlier local comparison over four FAQs using o200k_base estimated 461 input tokens versus 1,329 with three full hits, about 65% fewer. This excludes transport instructions and output. Gemini tokenization and billed usage may differ.

| Choice | Fit and cost |
|---|---|
| [LangChain chat models](https://docs.langchain.com/oss/python/langchain/models) | Optional shared model interface via init_chat_model. Useful for native provider switches. Adds integration packages and varying metadata. Keep simple HTTP adapters for lightweight installs. |
| [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence) and [interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) | Implemented for paused human replies. Carrier callbacks remain future work. Use durable checkpoints and replay-safe writes. The current local transitions already persist in SQL. |
| [CrewAI Flows](https://docs.crewai.com/en/concepts/flows) | Useful for delegating independent research or drafting. Multiple generated decisions add cost and verification work for a fixed return policy. |
| [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/models/) or [Google Gen AI SDK](https://ai.google.dev/gemini-api/docs/libraries) | Useful for provider features and tool integration. Switching requires mapping provider behavior and retesting contracts. No current need to give a model a transaction tool. |

Install the optional OpenAI integration with `.venv/bin/python -m pip install -r requirements-langchain.txt`. In normal mode set LLM_PROVIDER=langchain, LLM_MODEL=openai:MODEL_NAME and OPENAI_API_KEY. For google_genai:MODEL_NAME install langchain-google-genai and use GEMINI_API_KEY. For anthropic:MODEL_NAME install langchain-anthropic and use ANTHROPIC_API_KEY. Replace MODEL_NAME with an accessible model. Restart the worker. Missing adapters or credentials lead to review. The showcase forces offline mode. Tests stub generation and do not establish live access or pricing.
