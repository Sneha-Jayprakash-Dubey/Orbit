# 05 — Technical Architecture

## Current system

```mermaid
flowchart LR
  U[Browser: React + TypeScript] -->|same-origin /api| N[Frontend proxy / Nginx]
  N --> F[FastAPI: routes, auth, validation]
  F --> S[SQLAlchemy services and business rules]
  S --> P[(PostgreSQL: dev and production)]
  B[Browser Web Speech API] --> U
  U -->|transcript text and locale metadata| F
```

Repository evidence: `frontend/` uses React, TypeScript, and Vite; `backend/app/` contains FastAPI, Pydantic, SQLAlchemy, models, services, and a deterministic voice normalizer; `docker-compose.yml` defines the app stack with PostgreSQL. Browser recognition produces text; the backend does not receive raw audio. No Whisper dependency or bundled speech model is present.

## Database decision and status

**APPROVED:** PostgreSQL is the runtime database for development and production. SQLite is permitted for isolated tests and as the source for the one-time legacy importer only. Compose has a PostgreSQL service, a persistent named volume, readiness health check, psycopg, and backend configuration. The existing dated acceptance report says the PostgreSQL service could not be started in that environment and the opt-in integration test was skipped. Therefore actual connectivity, trigger behavior, auth persistence, transaction commit, and restart persistence are **not verified by that run**.

PostgreSQL startup now uses a versioned Alembic revision and installs append-only triggers. An unversioned existing PostgreSQL database is compared with the baseline schema before Alembic stamps it; mismatches halt startup without changing application tables. The migration chain has been exercised on disposable SQLite to verify upgrade, downgrade, and schema comparison, but actual PostgreSQL execution remains blocked by the unavailable Docker daemon in this environment. PostgreSQL migration/auth/transaction integration therefore remains **BLOCKED pending a live service**. The SQLite importer backs up its source, refuses non-empty PG targets, and copies in a transaction; it is not a runtime database layer.

`docker compose config` now succeeds without a `.env` file. Local no-file Compose uses PostgreSQL `trust` authentication on its private network, does not publish the database port, and is for development/demo only. A deployment must provide a strong `PGPASSWORD` and set `POSTGRES_HOST_AUTH_METHOD=scram-sha-256` through a secret manager. ORBIT has no external AI/API dependency or API-key read in the current code; browser speech uses the browser provider and has a typed fallback.

## Data boundaries and integrity

- Tenant boundary is the selected business/membership context; every read/write must be scoped and authorization checked server-side.
- Financial amounts are integer paise; quantities are integer milli-units. Currency is currently INR-context only.
- A draft/proposal is distinct from a committed transaction. Review, explicit confirmation, idempotency, and atomic service operations protect writes.
- Customer/supplier allocations and their balances are validated together. Inventory changes require configured product/unit/quantity; untracked stock is not inferred.
- Audit, payment allocation, reversal, and stock movement history is append-only through ordinary application/DB paths where triggers exist. A database administrator can alter those controls; this is not tamper-proof storage.
- New businesses are empty. No seeded sample transactions are used for claimed analytics.

## Authentication and authorization

Current code documents local salted PBKDF2-HMAC-SHA256 hashes, random session tokens stored by hash, HttpOnly/SameSite cookies, CSRF validation for cookie-authenticated writes, account throttling, server-side business membership and staff/owner permission checks. Secure cookie behavior is environment-aware. Tests mostly use SQLite fixtures; the PostgreSQL-specific integration test exists but was skipped in the recorded environment. Production HTTPS, trusted proxy configuration, secret management, account recovery, and independent threat review are not verified. See [risk controls](13_RISK_PRIVACY_SECURITY_AND_COMPLIANCE.md).

## Language and speech boundary

Browser Web Speech recognition is optional and provider-dependent. Current accepted locales are en-IN, hi-IN, and gu-IN. Language preferences persist per business and pass with the original transcript. Normalized parser text and structured draft fields are separate. Bounded parser tests do not verify live microphone accuracy or general interpretation. Browser/vendor network processing may apply; no offline recognition is claimed.

## Reliability and failure behavior

Every financial write should have bounded validation, business and role authorization, database transaction scope, idempotency, useful conflict response, and a recoverable user-visible status. Never report a transaction as saved until commit succeeds. Retry should use the same idempotency key. For database/network failure, preserve an unsaved draft only if the client can clearly distinguish it from committed state. Avoid silent fallback from PostgreSQL to SQLite in dev or prod.

## Proposed architecture work

1. Add PostgreSQL migration revisions and automated upgrade/rollback coverage.
2. Make PostgreSQL integration a required CI job with a disposable service; keep SQLite tests fast and explicitly labeled.
3. Add structured logging with tenant-safe redaction, request IDs, migration health, backup/restore checks, and alerting.
4. Define audio/transcript retention and consent, particularly when browser vendors process speech.
5. Add a capability-based language pipeline only after per-language data and evaluation sets exist; separate ASR, extraction, and UI quality.
6. Design query and integration boundaries before adding conversational analytics or external connectors.

### Voice interaction snapshot (2026-11-29)

Frontend `voiceService` adapts browser `SpeechRecognition`/`webkitSpeechRecognition` and `speechSynthesis`. It sends transcript text plus selected language/locale to the existing authenticated interpretation and draft APIs; ORBIT does not upload or persist raw audio. The browser may process recognition through its vendor service. Speech output uses only a reported matching language voice, with no English default fallback. There is no Whisper model, backend ASR provider, or speech API credential requirement. Browser permissions, locale availability, network and installed voices remain runtime dependencies. Confidence-aware noise handling is not implemented. The deterministic backend parser does not yet parse a sale and its partial payment as separate amounts.

## Current voice workflow implementation note (2026-11-29)

The browser adapter waits for the recognition session's `onend` before submitting accumulated final text and has a per-session duplicate guard. It preserves original recognized text separately from the editable command. It does not guarantee that the browser provider has correctly recognized the selected locale; provider availability, confidence, and network audio handling are browser-controlled.

A SALE draft may carry `payment_received_paise`. The service validates that the receipt has a customer and does not exceed the total. On confirmation, the normal transaction service creates the SALE, optional CUSTOMER_RECEIPT and allocation within the same SQLAlchemy transaction; existing idempotent draft confirmation protects retry. Tests cover SQLite-backed API behavior. No live PostgreSQL run is available in the current environment.

The client speech adapter selects only exact or same-language installed voices and returns unavailable when none is found. The composer surfaces a localized visual warning. It does not fall back to English audio. Speech output is still device-unverified; a matching `lang` value in code is not proof that a voice is installed.

## Reliability implementation update (2026-11-30)

The frontend now stores separate `recognition_language` and `speech_language` business preferences. The composer picker configures the next browser recognition session; transcript source language/locale is captured separately and survives picker changes. Transaction review/read-back uses the configured speech language and the structured draft. No automatic transcript-language detection is claimed. Empty recognition, partial capture, and captured-but-unrecognized states preserve visible text and have separate recovery guidance. Entity tabs/forms now have explicit ORBIT styles, and the same compact composer is reused on each business page.

Verification: backend 122 passed / 1 default-suite PG skip; the opt-in PG integration then passed against a separate disposable PostgreSQL 16 database. Frontend 60 passed and production build passed. The current Compose stack and API health were live-verified; only backend/frontend were rebuilt. No database migration/schema change or live business record write was performed. Physical speech, authenticated browser E2E, and target viewport checks remain unverified.
# Voice pipeline reliability update (2026-11-29)

Current selectable/accepted locales are en-IN, hi-IN, and gu-IN. Browser Web Speech supplies recognition; it is a browser/device service, not a bundled model, and it may depend on vendor networking. ORBIT stores transcript text, not raw audio. The transcript source is retained separately from normalized parser text and structured draft fields.

Normalization uses bounded language-specific cue and number lexicons, with number words converted only in currency/unit contexts. Intent/entity parsing then resolves candidate customer/supplier names within the authenticated business. Exact normalized matches may resolve; ambiguous matches ask the user; unknown candidates remain proposed draft fields. No fuzzy phonetic name substitution or entity creation occurs during interpretation.

The UI read-back is rendered from the pending structured draft, and source locale metadata is attached when that draft is created. Recognition session generations are invalidated when stopped or when language changes, preventing late callbacks from submitting stale text. Database writes remain behind explicit backend draft confirmation. No real microphone or audible TTS evidence is available for this update.



## End-to-end audit update (2026-11-29)

The pipeline is browser transcript and selected locale → normalize_transcript → deterministic intent/amount/product/party parsing → business-scoped matching → typed draft → shared review/read-back → explicit confirmation → transactional ledger write → history and database-derived summary. The audit fixed the missing Hindi currency-first receipt order and retained ambiguous counterparty text as typed review metadata (name, entity kind, and match options). That candidate does not create an entity. Frontend parse failures preserve current draft state. Authenticated GET /api/drafts lists only active drafts for the selected business so the UI can resume after reload. Speech synthesis waits briefly for voiceschanged and offers a retry. Automated checks do not establish physical device audio behavior.

