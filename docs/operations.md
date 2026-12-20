# Runtime decisions and deployment evidence

## Which work should be cached?

Keep the BGE encoder, intent reference vectors, approved FAQ embeddings, public manual sections, BM25 postings and local manual vectors warm per worker. The FAQ embedding cache holds four document sets keyed by their exact text and encoder revision. The manual loader checks the file digest before using cached passages. The persistent generation includes corpus digest, model, revision and section format. Rebuild after a generation change and restart workers. Version checks still run before automatic publication.

Do not share response caches across customers. Order state, refunds, staff ownership, inspection status and membership can change between turns. A similar question can name a different variant. The demo has short single-passage prompts and a zero-token offline path. There is no evidence of a net benefit from provider prompt caching or a Redis response cache. If future deployments use a long shared instruction prefix, measure provider-reported cache hits, cost and latency before enabling prefix reuse. Keep identities, transcripts, mutable evidence and commands outside that prefix.

## Context and agents

One LangGraph run owns each decision. The router receives the current sanitized question and minimal session context. Store tools receive a server-resolved account and structured references. Search reads only approved active public sections. Staff can inspect up to three current candidate passages. The model receives one selected versioned passage and a canonical topic. It never receives all search results, chat history, customer orders or evaluation labels. This limits token use and exposure to prompt injection. [Follow-up resolution](../app/agent/memory.py) can supply a single product or order reference from the immediately preceding verified reply in the same customer thread within 30 minutes. Ambiguous references may still require clarification.

The local QA reader estimates whether a short answer span exists. The NLI model estimates whether a draft sentence follows from a passage. Neither proves that the proposed reply answers the customer's actual question. Scores are staff diagnostics. Automatic manual sends require one of the reviewed complete question forms in [coverage.py](../app/agent/coverage.py), the right product and section, both automatic switches, an exact approved reply and a successful commit check. New phrasing goes to review. Broaden the approved scope only with new negative tests and independent answer review.

Separate development agents wrote independent cases, benchmarks and tests. Runtime delegation would add more model calls and competing interpretations of the same request. Use separate workers for throughput. Retain a single publication decision and authenticated staff authority.

## PostgreSQL manual index

Use a dedicated PostgreSQL database with the vector extension enabled by its administrator. Configure DATABASE_URL privately. The indexing role needs table and write privileges. The search path uses exact vector distances and a complete generation check. It intentionally avoids approximate nearest-neighbor tuning for 758 sections.

~~~sh
.venv/bin/python -m app.knowledge.manual_index
HF_HUB_OFFLINE=1 .venv/bin/python -m evals.vector_compare
~~~

Set MANUAL_PGVECTOR=true in the normal worker environment and restart. USE_PGVECTOR independently selects the FAQ index. Showcase forces local vectors. The builder atomically replaces one generation of whole and focused vectors. A missing section or mismatched content version raises an error. Worker failures retry and then hold the turn. To roll back, revert the corpus and approved digest together and select the corresponding generation, or switch back to the local index.

On temporary PostgreSQL 16 with pgvector, all 156 queries returned the same top ID and gate decision as the local backend. A deliberate missing row failed closed. The repeat run measured local p50/p95 of 7.6/8.0 ms and PostgreSQL 18.4/21.7 ms. These are sequential warm full searches on one machine. Both share an already loaded encoder for the second measurement. Persistence and centralized storage motivate PostgreSQL. The local index remains faster here. SQL returns two scores per section. For larger catalogs, benchmark database-side top-k candidate filtering, focused rescoring over the union and pooled connections before scaling.

## External authentication

The browser showcase uses demo cookies. The alternative API mode validates signed access tokens. Set AUTH_MODE=bearer, AUTH_ISSUER, AUTH_JWKS_URL, AUTH_AUDIENCE and SUPPORT_HOST before startup. Configure the exact HTTPS issuer and its trusted HTTPS JWKS endpoint. Run the API and worker independently. Do not use the demo launcher. Provision accounts and the identities table mapping (issuer, subject) to account ID through a trusted administrative process. Local SQL supplies the role and tier. A role string in a token cannot grant staff access.

~~~sh
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# Separate terminal with the same configured database
.venv/bin/python -m app.worker
~~~

Use a trusted HTTPS ingress, explicit allowed host and restricted forwarding proxies. Clients send Authorization with a Bearer access token and X-Support set to 1 for writes. The [identity adapter](../app/api/identity.py) pins RS256 and at+jwt, validates signature, expiry, issued-at time, issuer and audience, and rejects unmapped identities. The deployment requires an issuer compatible with that token profile. See the [PyJWT validation API](https://pyjwt.readthedocs.io/en/stable/api.html) and [JWT access token profile](https://www.rfc-editor.org/rfc/rfc9068.html).

[Integration tests](../tests/test_identity.py) sign real tokens with temporary keys, stub JWKS discovery and exercise forbidden roles, cookies, wrong audience, expiry, plain HTTP and readiness. Live login, key rotation, revocation, ingress configuration, rate limiting, MFA and browser SSO require a deployment-specific integration. The bundled demo login form cannot obtain bearer tokens.

## Monitoring and recovery

GET /ready returns 200 when SQL is reachable and the worker heartbeat is at most 150 seconds old. It returns 503 for missing or stale heartbeats and database errors. This check does not exercise models, the vector generation or downstream providers. Monitor queue age and backlogs independently. Alert routing and pages have not been tested.

The [trace probe](../evals/trace_delivery.py) publishes one fictional FAQ in a temporary SQLite database and checks an external Langfuse project for the same trace ID. Install requirements-telemetry.txt. Configure LANGFUSE_BASE_URL, LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY privately for a disposable project before running `.venv/bin/python -m evals.trace_delivery`. The probe requires the v2 observations API. It explicitly exports synthetic telemetry to the configured instance. Normal deployment uses separate OTLP settings described in [setup](setup.md).

A local Docker Langfuse 4 stack received six spans including the probe, worker, route, FAQ, draft and verification. Readback confirmed the same trace ID and absence of the question string. The test stack and test volumes were removed. This verifies delivery to a separate self-hosted service. Hosted Langfuse, sampling, access controls and retention still need deployment checks. See [load and recovery](load.md) for lease fencing and concurrency.
