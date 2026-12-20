# Trailhead Outfitters commerce specification

The local demo uses USD and synthetic records. The customer chooses a profile in the isolated showcase. Signed-in sessions determine ownership. A name, membership claim or order number in chat never authenticates anyone. Normal mode requires a password. Staff always sign in.

## Try the scenarios

Launch `.venv/bin/python -m app.demo --showcase`. Open [the portal](http://127.0.0.1:8000). Keep the first-run admin password for a separate private window. The showcase uses its own persistent SQLite file and forces offline drafting and automatic verified replies. A model cache is required for semantic routing.

| Profile | Question or task | Expected result on a fresh database |
|---|---|---|
| Asha · Standard | Where is my order TH-1001? | A delivered jacket and a daypack in transit, each with its own tracking number. Without a number, ask which order. TH-1002 is processing. |
| Dev · Plus | Can I return my order TH-2001? | The fleece is within 45 days. The final-sale mug needs staff review. |
| Sam · Summit | Where is my refund TH-4001? | One pair of socks has an issued $22 refund. The boots have a separate return window. |
| Leela · Standard | Where is my refund TH-5001? | A failed refund goes to staff. The duffel is past its deadline. |
| Asha | Where is my order TH-2001? | Ask her to check the reference. Reveal nothing about Dev. |

Open **My orders & returns**, choose one of Asha’s two jackets, select unused with tags, then **Check options**. Verify the fee, then **Confirm return**. In the staff panel refresh **Order requests & refund approvals**, record a reason and confirm inspection. Review the simulated $81.05 refund and approve or decline it. Refresh My orders. Approval means pending settlement. No funds move.

## Policy RET-v1

These are proposed fictional business defaults for review. Purchase membership is independent of VIP support priority. The deadline is the delivery date plus 30 days for Standard, 45 for Plus or 60 for Summit, inclusive in UTC. Seed dates are relative to first initialization. The clock continues on later visits.

- A delivered, in-window item in original condition with tags qualifies. A customer can also report a damaged, defective or incorrect item. Those reasons waive the fee under [RET-1](../data/articles.json). Otherwise deduct $7.95 once per return request, including a staff-approved exception.
- Check available units after prior active requests. Reject excess quantities and cancelled lines. Staff review final sale, unknown condition, used items and dates outside or missing from the window. Recheck condition at inspection.
- Cancellations, exchanges, replacements, missing deliveries and address changes create staff work. Acceptance records a processing decision. Fulfillment, new address collection, inventory reservation and carrier changes require future connectors.
- A direct refund request is a staff-only exception with separate acceptance and approval steps. Ordinary returns require inspection. Compute the simulated amount from quantity times unit price less label fee, in cents. Block nonpositive payouts. Taxes, discounts, payment reconciliation and multi-currency settlement remain outside the fixture.
- A failed recorded refund requires staff investigation. A partial refund applies only to the recorded units. No automatic retry of a failed transfer.

## Contracts and authority

| Operation | Boundary |
|---|---|
| GET /orders | Return validated lines and case summaries for the signed-in customer. |
| POST /items/{line}/preview | Accept kind, integer quantity and reason. Recompute eligibility, deadline, wording, fee and a fingerprint. No writes. |
| POST /items/{line}/confirm | Require identical details, fingerprint and explicit boolean confirmation. Lock and recompute. Reject stale offers. A replay returns its existing receipt. |
| GET /admin/requests | Show pending work with order, customer, membership, item, policy version and amount inputs. |
| POST /admin/requests/{id} | Require a staff session, allowed state transition and reason. Record the actor and event in the same transaction. |

Eligible confirmations create a return. Other allowed requests enter staff review. Staff can decline, accept a return for inspection, accept a direct refund for approval, or accept another task for processing. Failed inspections and declined refunds close the request. A successful inspection moves to approval. Approval creates one simulated refund. Chat and voice cannot execute these commands.

[Store reads](../app/commerce/store.py) and [case transitions](../app/commerce/actions.py) currently use SQL. Replace these boundaries with authenticated connectors that preserve ownership, per-item quantities, version checks, replay protection and audit events. Reconcile remote writes before retrying. Keep eligibility rules in [policy.py](../app/commerce/policy.py).

## Evidence and security

A customer sees the answer or a handoff, with public FAQ links where available. Staff can inspect a turn’s processing trace. The [decision contract](../app/contracts.py) records turn and customer IDs, the worker decision, verification, answer and optional model draft. The [lookup contract](../app/commerce/lookup.py) adds membership at purchase, order and line IDs, a snapshot digest and applicable policy wording and version. Store replies use zero model input tokens. The model answer stays null. A later human reply is recorded separately with its reviewer and reason.

The worker treats text and speech transcripts as untrusted input. [Strict validation](https://docs.pydantic.dev/latest/concepts/strict_mode/) rejects extra request fields, coerced quantities and malformed drafts. Non-audio writes require a bounded Content-Length. Audio is limited separately. The drafting adapter receives one canonical public question or manual topic and its approved passage. Private records, raw customer instructions and tools stay outside model context. A changed quote, source, digest or draft blocks publication. The worker reads current evidence again before committing. See OWASP guidance on [prompt injection](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html) and [authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

Store reads use local semantic classification. Similarity can misread mixed intents. It never grants write access. Track urgent misses, irrelevant replies, cross-account exposure, stale offers and duplicate effects separately. Staff metrics cover queue age, worker heartbeat, latencies, handoffs, invalid drafts, lookups, reported input tokens and pending requests. Counts reflect stored turns, not a provider invoice.

## Release gates

Before connecting real accounts, disable demo provisioning, deploy strong identity and scoped roles, require secure transport, enforce abuse limits, redact and expire traces, and test backups and recovery. Add external alerting, independent approvals for sensitive transactions, reconciliation and load tests against the intended database. Validate mixed-language urgency, browser sessions and microphone playback. Keep automatic replies disabled for real customers until reviewed.
