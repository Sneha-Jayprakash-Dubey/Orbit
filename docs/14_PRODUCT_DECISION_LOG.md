# 14 — Product Decision Log

This log distinguishes user-approved decisions (**APPROVED**) from recommendations (**PROPOSED**) and implementation evidence (**VERIFIED**). Newer explicit user decisions take precedence over older repository prose; historical statements remain visible with dates and context.

| ID / date | Decision | Status / reason | Alternatives considered | Impact / superseded record |
|---|---|---|---|---|
| D-01 · 2026-11-29 | Validate two customer segments: digitally underserved and digitally dissatisfied, sharing one product foundation and separate adoption journeys. | APPROVED by user in product brief; segment needs differ. | Single generic segment; separate unrelated products. | Personas, onboarding and GTM differ; ledger/identity/transaction foundation stays common. |
| D-02 · 2026-11-29 | Initial validation focuses on owner-operated retail; broader small business is long-term vision. | APPROVED by user; evidence-driven scope. | Build for all industries immediately. | Roadmap treats vertical expansion as evidence-gated. |
| D-03 · 2026-11-29 | PostgreSQL is the selected runtime DB for development and production. | APPROVED by user update and current README/Compose. | SQLite runtime. | Runtime config and Compose use PG; SQLite remains tests/import source. Live integration status remains separate and unverified in the dated report. Older SQLite prose is historical. |
| D-04 · 2026-11-29 | Multilingual capability is a core product requirement. | APPROVED by user. | English-only product. | Must complete recognition, extraction, clarification, review, UI, recovery per language. Existing English-only docs are historical, not an override. |
| D-05 · 2026-11-29 | Do not claim voice or multilingual capability alone is differentiation. | APPROVED by user. | “Voice-first” as sole advantage. | Evaluate reliable business understanding, connected records, simplicity, trust, measurable outcomes. |
| D-06 · prior implementation / date in acceptance report | Draft review and explicit confirmation precede financial persistence; duplicate retries are idempotent. | Existing product principle, verified by tests; exact original decision date not established. | Automatic posting. | Preserves user control and ledger integrity; do not invent provenance date. |
| D-07 · 2026-11-29 | Establish language-by-language end-to-end evaluation and PostgreSQL CI/versioned migrations before broad claims. | PROPOSED Codex recommendation. | Rely on parser fixtures/create_all only. | Additional engineering and measurement work; not yet implemented/approved as a release date. |
| D-08 · 2026-11-29 | Complement existing software before proposing replacement; investigate integrations only for a named workflow. | APPROVED direction from user brief. | Immediate replacement; generic integrations. | Requires source-of-truth and reconciliation design; no compatibility claims. |

## Reconciliation policy

When older docs conflict, retain dated evidence but point readers to this log and [implementation status](IMPLEMENTATION_STATUS.md). Do not edit old content in a way that obscures when it was true or what test produced it. Record future changes here with date, source/approver, rationale, alternatives, and migration impact.
