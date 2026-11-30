# ORBIT Completion Checklist

Priorities are ordered by risk to saved records and demo readiness. Status reflects this repository inspection on 2026-11-29.

## P0 — Preserve correctness

- [x] Inspect backend routes, data models, startup schema handling, auth/session controls, speech parser, frontend routes/components, and existing tests.
- [x] Keep backend and frontend tests green without weakening assertions.
- [x] Re-run production build, SQLite workflow/migration checks, and API smoke checks after changes; PostgreSQL checks are tracked separately below.
- [x] Run browser registration, typed expense draft, explicit confirmation, and history checks; inspect console and horizontal overflow at 390px, 768px, 1036px, and desktop.

## P1 — Complete mandatory product flows

- [x] Registration, login, business onboarding, business-scoped sessions, CSRF checks, and database-backed login throttling exist in the current implementation.
- [x] Draft review, validation, explicit confirmation, duplicate confirmation protection, sales, purchases, expenses, receipts, payments, allocations, corrections, and reversals exist in the current implementation.
- [x] Entity CRUD, inventory movements, and database-backed dashboard summaries exist in the current implementation.
- [x] Add visible transaction search and filters for type and date; backend currently supports server-side type and date-range filters.
- [ ] Clarify user-facing delete behavior: financial history is immutable and records are reversed through an approval proposal.
- [ ] Implement localized UI strings. Language preferences persist, but the rendered interface is currently English.
- [x] Validate responsive layouts at all required widths; the 768px header overflow is fixed by moving the compact-header breakpoint to 800px.

## P2 — Verify speech claims and deployment

- [x] Inspect speech implementation and dependencies: the browser Web Speech API is used; no Whisper package/model or local audio model is present.
- [x] Backend parser tests exercise rule-based commands for English, Hindi, Gujarati, Marathi, and Hinglish, including all five financial intents.
- [ ] Verify microphone transcription and end-to-end draft workflows per language using a real supported browser/provider. Parser tests do not prove microphone accuracy; only English microphone usage is documented.
- [x] Keep language claims limited to verified browser speech and tested parser behavior; no offline or Whisper claim.
- [ ] Run PostgreSQL connectivity, trigger initialization, authentication, transaction, and persistence checks against a live server. psycopg is installed and the opt-in test is ready, but this machine has no PostgreSQL listener; Docker Desktop's service cannot be opened and its daemon is unavailable.
- [x] Record final test counts, browser widths, speech evidence, blockers, and readiness verdict in the acceptance report.

## Known architecture limits

- PostgreSQL schema setup uses SQLAlchemy `create_all` and trigger installation; there is no versioned Alembic migration chain. The SQLite importer is transactional on the PostgreSQL side and preserves a source backup. Its row-copy logic passed a SQLite-backed unit check; PostgreSQL integration remains pending.
- The workspace has no `.git` metadata, so repository status and clean-clone checks are unavailable.
- Frontend test dependencies are installed locally. Browser end-to-end tooling is not configured in the frontend package scripts.


## Current documentation crosswalk (2026-11-29)

See [implementation status](IMPLEMENTATION_STATUS.md), [testing gates](11_TESTING_AND_ACCEPTANCE_CRITERIA.md), and [decision log](14_PRODUCT_DECISION_LOG.md). Older SQLite, English-only, or layout statements above may describe an earlier state; retain their dated context and do not use them as current acceptance evidence.
