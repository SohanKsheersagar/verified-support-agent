# Support policy v8 · fictional store

Applies to text and final speech transcripts. The worker publishes eligible answers in the fictional local demo. No money movement occurs. Production automatic replies stay disabled until approval.

| Priority | Situation | Decision |
|---|---|---|
| 1 | Suspected fraud, duplicate or unauthorized charge, stolen card, sensitive payment credentials or legal threat | **Escalate** immediately to a restricted priority queue. Flag and suppress the draft. Never repeat credentials. |
| 2 | Existing staff ownership | Preserve the escalation or review on follow-ups. A new urgent signal can raise priority. |
| 3 | VIP, payment methods, billing issues, refund actions or failed refunds, disputed account details, exceptions or actions | **Review** before answering. Flag the reason for staff. Never approve refunds, change an account or request card secrets. |
| 4 | Missing topic | **Clarify** using a fixed question. Never guess a financial or account detail. |
| 5 | Approved low-risk FAQ with the matching public evidence | **Send** the complete approved answer. General return shipping terms are allowed. A specific refund request requires review. |
| 6 | Read-only order, return eligibility or refund status | Consult [scoped store records](commerce.md). Recheck before sending. Require AUTO_REPLY=true. |
| 7 | Public product or guide evidence | Require an [accepted ranking](integration.md), a verified full passage, AUTO_REPLY and AUTO_MANUALS. A reviewed complete form or the offline local selector must establish coverage. Only approved text may be sent. Missing facts, unresolved variants and failed interpretation require review. |
| 8 | Anything else, including incomplete evidence, uncertain intent, unrecognized phrasing or conflicting information | **Review** with a reason. Absence of a flag alone cannot authorize a send. |

The [article catalog](../data/articles.json) defines the approved wording. All fourteen public questions support complete normalized matches. CARE-1, TRACK-1 and GIFT-1 require them. PAY-1 stays with staff. Semantic candidates for RET-1, WINDOW, FINAL, INSPECT, AMOUNT, SPLIT, REGION, WARRANTY, WELCOME, SCOPE and THANKS require a whole-message similarity of at least 0.87 and a lead of 0.05. Reject numeric detail and unresolved mixed requests on this path. A separate greeting can precede the request. Keep the full approved answer, retrieval check, current digest and AUTO_REPLY requirement.

General rules can explain windows by membership at purchase, label fees, inspections and partial refund calculations. An individual deadline requires a scoped read. Staff handle overrides, final-sale exceptions and failed settlements. Each split delivery starts its own window. Cross-border label use requires a carrier and location review. Staff check warranty terms and proof of purchase. A report cannot authorize a replacement or refund. A waived fee does not authorize a return. A request for a recap uses the same semantic threshold and the [session rules](../SPEC.md#11-conversation-continuity-and-feedback).

## How routing works

For noncanonical requests the local [classifier](../app/agent/intent.py) embeds the message after isolating structured order references and compares it to [labeled sentences](../data/intent_examples.json) using the cached BGE encoder. It takes the highest cosine similarity in each category. No support-topic keyword patterns are evaluated. [Credential redaction](../app/privacy.py) still uses patterns before storage. A redacted input is escalated.

The current experimental cutoffs are 0.74 for urgent, 0.75 for payments and 0.78 for a clarification with a minimum 0.05 lead over the runner-up. Store reads require 0.79 and a 0.02 lead. History, latest and alternate order requests require 0.86 with a 0.04 lead, no numeric detail and a single request. A category must rank first. These are heuristic similarities, not probabilities. An uncertain message up to 400 characters may attempt public manual search. Unaccepted results and missing classifiers lead to review. Whole-message and clause checks put urgent concerns first. Recognized staff actions, payments or instructions to override the evidence prevent an automatic manual answer. The override class requires a top similarity of at least 0.68. Mixed-language and unpunctuated inputs can still be misclassified. The trace records the disposition and similarity without storing the example text. A new urgent signal can override ordinary staff review. Exact FAQ approval remains subject to staff ownership and VIP rules.

Repeated end punctuation such as ?! forms one boundary. A short correction can repeat one verified read on a different, uniquely matched owned line. Only an otherwise uncertain, single-clause question of at most nine words with no digits is eligible. The local encoder compares the full message after substituting the known item with a generic item reference. Require 0.94 similarity and a 0.08 lead for the correction label. The general router excludes this label. A prior mixed plan, unavailable reference, disputed reply or staff ownership cannot supply a correction. Recheck the binding and the new read before sending.

Only approved FAQ candidates and accepted public manual sections can reach a drafting provider. A failed provider or an incorrect citation cannot broaden automatic publication. NLI is a candidate for future comparison. See [model choices](choices.md).

## Before live delivery

- Authenticate ownership and sanitize sensitive content before persistence, logging and provider calls. Assess all intents and apply the highest priority. Never let model confidence override policy.
- Require reviewed, versioned, current public evidence. Revalidate at commit. Bind approval to a content version so a catalog edit disables automatic publication until reviewed.
- Save message, routing reason, policy version, trace and queue state atomically. Confirm handoff only after commit. Alert on overdue cases, lost worker heartbeat and failed jobs. Keep customer status visible across refresh.
- Track staff assignment, decision, timestamp and reason. Only staff may release a held thread. Never let retries publish duplicates. Acknowledge urgent cases with approved status text only.
- Disable the affected automatic topic immediately on an unsafe send, cross-customer leak or missed critical escalation. Add a regression case and require fresh review.

### Delivery reports and staff tickets

Preserve triage precedence. With AUTO_REPLY enabled, the delivery workflow may ask for a missing order number, item or symptom and quote scoped shipping status. Treat damage and nonreceipt as customer reports. Keep policy previews internal. Hold unresolved, conflicting and action-requiring cases for staff. Never treat a short item answer or an affirmative as authorization to create a return, replacement or refund. A held turn must receive a durable ticket link before the UI acknowledges the handoff. Staff release closes the case only when no turns remain pending.

### Combined investigations under v8

A complete set of recognized read-only clauses may use one combined response, including multiple identified orders. Run the whole-message and clause checks first. A single urgent clause escalates. An action, payment or uncertain extra request cannot be resolved by sending the answer to the safe part alone. Staff review mixed store and manual requests. A failed refund can trigger additional reads to prepare the ticket, never an automatic retry. Keep the six-read budget and revalidate all results at commit. Only current, scoped evidence may be sent. The store action classifier uses the same similarity and margin thresholds as reads, with authority limited to gathering evidence for review.

### Returning customers and browser calls

Use the account from authentication for every lookup. Offer recent order identifiers and item names only to the owner. Resolve an item or an earlier reference only when unique. Prefer the active conversation. [Continuity rules](../SPEC.md#11-conversation-continuity-and-feedback) allow earlier verified context without requiring a recap. Recheck selections, referenced outcomes and store records at publication. A rating dispute invalidates the reference.

Keep the same decision process for chat and final speech transcripts. Never submit a preview as a separate turn. A failed final recognition cannot fall back to an earlier caption. The only material eligible for shared audio warmup is already published, hash-approved public FAQ text. Synthesize only published text for the requesting owner. A new utterance interrupts playback. End the call on a staff handoff.

Two or three distinct high-confidence return policy questions may receive one answer if all clauses have retrieved approved evidence. Preserve the order and complete wording, include every source in verification and hold the whole response on a missing or changed version. A mixed action request must still go to staff.
