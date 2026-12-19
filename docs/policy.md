# Support policy v1 · fictional store

Applies to text and final speech transcripts. The offline engine returns a proposed decision only. No customer delivery or money movement occurs. Production automatic replies stay disabled until approval.

| Priority | Situation | Decision |
|---|---|---|
| 1 | Suspected fraud, duplicate or unauthorized charge, stolen card, sensitive payment credentials or legal threat | **Escalate** immediately to a restricted priority queue. Flag and suppress the draft. Never repeat credentials. |
| 2 | Existing staff ownership | Preserve the escalation or review on follow-ups. A new urgent signal can raise priority. |
| 3 | VIP, payment methods, billing issues, refunds, disputed account details, exceptions or actions | **Review** before answering. Flag the reason for staff. Never approve refunds, change an account or request card secrets. |
| 4 | Missing topic | **Clarify** using a fixed question. Never guess a financial or account detail. |
| 5 | Approved low-risk FAQ with the matching public evidence | **Send** the complete approved answer. General return shipping terms are allowed. A specific refund request requires review. |
| 6 | Anything else, including incomplete evidence, uncertain intent, unrecognized phrasing or conflicting information | **Review** with a reason. Absence of a flag alone cannot authorize a send. |

The [article catalog](../data/articles.json) defines the approved wording. Only RET-1, CARE-1, TRACK-1 and GIFT-1 are eligible. PAY-1 is for staff. Existing recognition uses narrow English rules and near-exact FAQ wording. Unsupported urgent wording may enter ordinary review. Record this as a missed escalation in evaluations.

## Before live delivery

- Authenticate ownership and sanitize sensitive content before persistence, logging and provider calls. Assess all intents and apply the highest priority. Never let model confidence override policy.
- Require reviewed, versioned, current public evidence. Revalidate at commit. Bind approval to a content version so a catalog edit disables automatic publication until reviewed.
- Save message, routing reason, policy version, trace and queue state atomically. Confirm handoff only after commit. Alert on overdue cases, lost worker heartbeat and failed jobs. Keep customer status visible across refresh.
- Track staff assignment, decision, timestamp and reason. Only staff may release a held thread. Never let retries publish duplicates. Acknowledge urgent cases with approved status text only.
- Disable the affected automatic topic immediately on an unsafe send, cross-customer leak or missed critical escalation. Add a regression case and require fresh review.
