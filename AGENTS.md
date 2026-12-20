# Working in support

Read [routing policy](docs/policy.md), [evaluation guide](docs/evaluations.md), [SPEC.md](SPEC.md), [integration design](docs/integration.md), [build checklist](docs/plan.md) and [changelog.md](changelog.md) before changing behavior. Build from scratch in this folder. Follow the sequential ownership and verification plan. Work inline unless explicitly delegated.

## Code organization and reuse

- Use the **Ponytail** skill (`$ponytail`) for every implementation and review. Keep code scalable, modular, maintainable, reusable and readable. Never put bulk implementation in a single file. Split by responsibility and keep one clear owner for each behavior.
- Before building any new functionality, query Graphify, search the current code and tests for reusable functions, services, components and dependencies, then inspect their callers. Reuse or extend an existing solution when it fits. Avoid duplicate implementations and speculative wrappers.
- Target 200 lines or fewer per handwritten code file. Split larger files before they reach the hard ceiling of 300 lines. Keep generated lockfiles and fixtures separate from source. Check file lengths, imports, public commands and affected tests before completion.
- Keep the LangGraph turn workflow in app/agent. Preserve interrupt replay safety and lease fencing. Keep manual retrieval labels separate from runtime data and rerun the hybrid benchmark after ranking changes. Keep HTTP handlers in app/api, decision logic in app/agent, provider adapters in app/llm, retrieval in app/knowledge, audio processing in app/speech and persistence in app/storage. Keep provider-specific payloads, model names and credentials out of routing and verification.
- Use full-message semantic classification for support intent. Do not add keyword lists for routing. Credential redaction belongs in app/privacy.py. Keep financial actions and automatic publication subject to explicit policy.

## Development workflow

- Test changed behavior and failure paths. Keep the offline demo runnable without a hosted provider.
- Use **Graphify** (`$gsd-graphify`) for faster navigation and lower token use. Once source exists, check `.planning/config.json` for `graphify.enabled`. Enable it for this workspace during setup, then run `$gsd-graphify build`. Query relevant symbols before reading broad directories. Confirm results in source and refresh after structural changes. If unavailable, use targeted searches. Keep secrets, transcripts, databases and model caches outside graph inputs.
- Treat `../support-agent`, `../cxFirst` and `../id8nxt/grounded-or-not` as read-only references. Study behavior only. Write new code and tests. Avoid runtime imports from siblings. Never copy their environments, accounts, database files or caches.
- Update [changelog.md](changelog.md) with each meaningful change, date, verification performed and limitations. Mark a checklist item complete only with evidence. Keep the spec current when approved decisions change.

## Invariants

One authenticated thread, one shared text and voice workflow, one publication decision per turn. Keep drafts, diagnostics and internal sources staff-only. Verify before publishing or synthesizing. Keep human replies attributable. Test duplicate delivery, authorization and failure recovery whenever these paths change.

Use synthetic fixtures by default. Keep credentials on the server. Do not print keys, log raw audio or commit local environments. Never switch to a billable provider automatically.
