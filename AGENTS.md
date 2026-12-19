# Working in support

Read [routing policy](docs/policy.md), [evaluation guide](docs/evaluations.md), [SPEC.md](SPEC.md), [integration design](docs/integration.md), [build checklist](docs/plan.md) and [changelog.md](changelog.md) before changing behavior. Build from scratch in this folder. Follow the sequential ownership and verification plan. Work inline unless explicitly delegated.

## Development workflow

- Use the **Ponytail** skill (`$ponytail`) for implementation and review. Reuse project-local code, keep modules focused and generally within 200 lines, and test changed behavior and failure paths.
- Use **Graphify** (`$gsd-graphify`) for faster navigation and lower token use. Once source exists, check `.planning/config.json` for `graphify.enabled`. Enable it for this workspace during setup, then run `$gsd-graphify build`. Query relevant symbols before reading broad directories. Confirm results in source and refresh after structural changes. If unavailable, use targeted searches. Keep secrets, transcripts, databases and model caches outside graph inputs.
- Treat `../support-agent`, `../cxFirst` and `../id8nxt/grounded-or-not` as read-only references. Study behavior only. Write new code and tests. Avoid runtime imports from siblings. Never copy their environments, accounts, database files or caches.
- Update [changelog.md](changelog.md) with each meaningful change, date, verification performed and limitations. Mark a checklist item complete only with evidence. Keep the spec current when approved decisions change.

## Invariants

One authenticated thread, one shared text and voice workflow, one publication decision per turn. Keep drafts, diagnostics and internal sources staff-only. Verify before publishing or synthesizing. Keep human replies attributable. Test duplicate delivery, authorization and failure recovery whenever these paths change.

Use synthetic fixtures by default. Keep credentials on the server. Do not print keys, log raw audio or commit local environments. Never switch to a billable provider automatically.
