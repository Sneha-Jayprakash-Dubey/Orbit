# 04 — Product Requirements Document

**Scope:** Shared core for owner-operated retail validation across two adoption segments. The requirements are not all implemented. Code-backed states are in [implementation status](IMPLEMENTATION_STATUS.md).

## Actors and key flow

- **Owner:** registers, creates/selects a business, manages entities/members, can review/correct/reverse records.
- **Staff:** may read and create/confirm drafts within assigned business permissions; management actions are restricted.
- **User flow:** choose language → capture speech or text → preserve source transcript → extract intent/fields → ask for unresolved material choices → review exact draft → explicit confirmation → persist one atomic transaction → retrieve and correct through authorized workflow.

```mermaid
flowchart LR
  A[Speak or type] --> B[Preserve original transcript]
  B --> C[Extract intent and fields]
  C --> D{Complete and consistent?}
  D -- no --> E[Clarify or edit]
  E --> C
  D -- yes --> F[Review exact draft]
  F --> G{User confirms?}
  G -- no --> H[Cancel or revise]
  G -- yes --> I[Atomic idempotent write]
  I --> J[Searchable ledger and dashboard]
```

## Requirement traceability

Status in this table reflects current evidence, not roadmap intent. P = PROPOSED, A = APPROVED, I = IN PROGRESS, T = TESTED, D = DEFERRED.

| ID | Problem / segment | User story and requirement | Acceptance criteria | Test reference | Status |
|---|---|---|---|---|---|
| AUTH-01 | Access/trust; A+B | As an owner, register, log in/out, and retain an isolated business session. | Password is salted/hashed; session token is not stored raw; revoked/expired sessions fail; cross-business access is denied. | `test_workflow.py::test_expired_and_revoked_sessions_are_rejected`, `test_cross_business_entity_access_is_denied` | T (SQLite fixtures); PG path pending |
| AUTH-02 | Unauthorized writes; A+B | As a user, only authorized same-origin actions mutate records. | CSRF required; login failures throttled; staff restrictions enforced server-side. | `test_csrf_token_is_required_for_cookie_authenticated_writes`, `test_login_rate_limit_and_valid_login`, `test_login_rate_limit_survives_app_restart` | T (SQLite); PG integration pending |
| BIZ-01 | Setup burden; A+B | Create a business with minimal required information and start empty. | No fabricated/seeded ledger entries; business membership selected explicitly when ambiguous. | `test_empty_business_setup_and_entity_crud`, `test_multiple_business_membership_requires_explicit_business_selection` | T |
| LANG-01 | Language barrier; A+B | Set and persist interface, recognition, transcript-source, and read-back language metadata separately; display original text separately from editable text. | Recognition and read-back preferences persist separately; changing recognition language does not relabel an existing transcript. The browser does not provide verified actual transcript-language detection here. | `test_interpretation_keeps_language_and_recognition_locale_as_separate_metadata`; VoiceComposer/App preference tests | PARTIALLY IMPLEMENTED; full UI English and live speech NOT TESTED |
| VOICE-01 | Entry effort; A+B | Capture speech where browser supports it; fall back to typed entry. | Recognition failure is visible and recoverable; do not save without review/confirmation. | `VoiceComposer.test.tsx`; acceptance report English browser flow | T for constrained flow; live only English |
| PARSE-01 | Wrong intent/fields; A+B | Extract SALE, PURCHASE, EXPENSE, CUSTOMER_RECEIPT, SUPPLIER_PAYMENT and report ambiguity. | Unknown party/product, conflicting verbs, missing fields, date/amount conflicts block or request clarification; no substitution. | `test_interpretation_parses_all_five_intents_without_writing_records`, `test_conflicting_transaction_verbs_require_intent_clarification`, `test_unknown_entity_requires_clarification_without_substitution` | T for tested grammar |
| REVIEW-01 | Trust; A+B | Review and edit all material fields before saving. | Draft changes invalidate prior review; unresolved choices block confirmation; saved state is explicit. | `test_draft_edit_invalidates_review_and_confirmation_is_idempotent`, frontend `DraftReview.test.tsx` | T |
| LEDGER-01 | Reliable records; A+B | Confirm a financial action exactly once, preserving actor, business, and source. | Idempotent retry returns same result; one confirmation produces one ledger action; conflicting stale draft is rejected. | `test_multi_transaction_allocation_partial_balance_and_retry_idempotency`, `test_stale_action_is_rejected_and_marked_stale` | T in SQLite; PG pending |
| MONEY-01 | Arithmetic; A+B | Represent INR amount exactly and reconcile transaction lines. | Integer paise; quantity in milli-units; validation rejects non-integer paise, invalid dates/amounts, and inconsistent totals. | `test_date_and_money_integer_arithmetic`, `test_invalid_item_rows_and_non_integer_paise_are_rejected_consistently`, `test_transaction_items_reconcile_and_stock_movement_requires_product_unit` | T |
| BAL-01 | Payment tracking; A+B | Allocate customer/supplier payments and maintain outstanding balances. | Partial allocations respect limits; reversal releases allocation once; atomic rollback on invalid combined changes. | `test_multi_transaction_allocation_partial_balance_and_retry_idempotency`, `test_multi_allocation_approval_revalidates_all_limits_and_rolls_back` | T in SQLite |
| INV-01 | Inventory consistency; retail A+B | Track stock only when a product and valid unit/quantity are configured. | Walk-in sale need not create customer; untracked stock is not mutated; movements append-only. | `test_walk_in_sale_does_not_require_customer_and_respects_untracked_stock`, `test_transaction_items_reconcile_and_stock_movement_requires_product_unit` | T |
| SEARCH-01 | Retrieval; A+B | Search transaction history and filter by type/date. | Results are business-scoped, match entered filters, and show relevant detail. | `frontend/src/components/TransactionHistory.test.tsx`; API history tests in `test_workflow.py` | T |
| DASH-01 | Useful reporting; A+B | View dashboard totals based on persisted business records. | Totals derive from DB and respect business scope/date definitions. | `test_frontend_visible_dashboard_is_database_derived` | T (SQLite fixtures) |
| CORR-01 | Error recovery; A+B | Correct or reverse a confirmed transaction with traceability. | Correction/reversal requires authorization and separate confirmation; financial/audit event tables reject update/delete in ordinary DB paths. | `test_reversal_requires_separate_confirmation`, append-only tests in `test_workflow.py` | T in SQLite; PG triggers pending |
| DUP-01 | Duplicate risk; A+B | Prevent retry/duplicate confirmation. | Same idempotency token cannot create another transaction; response is deterministic. | `test_we_got_customer_payment_can_be_reviewed_and_confirmed_once`, `test_draft_edit_invalidates_review_and_confirmation_is_idempotent` | T |
| PG-01 | Persistence; A+B | Use PostgreSQL in dev and production. | Dedicated isolated PG connection, startup schema/guards, auth, transaction, retry, history/dashboard read, rollback, and restart read-back pass. | `test_postgresql_connectivity_migration_auth_and_transaction_flow` | IMPLEMENTED AND LIVE-VERIFIED on disposable PostgreSQL 16 (2026-11-30); production hardening remains separate |
| UI-01 | Language access; A+B | Localize core interface, validation, help, and confirmation for each declared supported language. | Every declared locale passes language-level acceptance; no mixed-language critical path. | No complete localization acceptance suite yet | PROPOSED / IN PROGRESS |
| BI-01 | Limited access to records; especially B | Ask a natural-language question about persisted data with cited structured answer. | Answer is DB-derived, scoped, explainable, and refuses unsupported/ambiguous queries. | No implementation/test found | DEFERRED |
| INT-01 | Fragmentation; B | Exchange records safely with current business software. | Explicit schema, preview, reconciliation, error handling, and no claim of unsupported compatibility. | No integration test found | DEFERRED |

## Data and validation rules

- Store financial amounts as integer paise; quantities use integer milli-units as currently modeled. Never use floating-point arithmetic for ledger totals.
- Use Asia/Kolkata business date behavior where the current parser defines relative dates; make timezone and date source explicit in future UX.
- Preserve source transcript separately from edited command; transcript/script fidelity is a language requirement.
- Resolve entities by explicit business-scoped IDs; unknown or ambiguous names require clarification rather than silent substitution.
- Confirmations must be atomic, idempotent, business-scoped, and attributable to an actor.
- Maintain append-only audit/ledger history for corrections and reversals; never rewrite history as if the original event did not happen.
- Apply stock movements only when configured product/unit data supports the operation.

## Out of scope until evidence and design

Automatic posting, general-purpose LLM interpretation, offline ASR/sync, direct bank/payment rails, GST/compliance certification, external accounting integrations, bulk historical migration, and conversational analytics are not current capabilities. Refer to [architecture](05_TECHNICAL_ARCHITECTURE.md) and [roadmap](09_PRODUCT_ROADMAP_AND_PRIORITIZATION.md).

## Voice-first transaction acceptance update (2026-11-29)

Current language scope is Gujarati (gu-IN), Hindi (hi-IN), and Indian English (en-IN). Typed transcript and visual controls remain fallbacks; locale selection is not proof of live recognition. Gujarati/Hindi microphone and spoken-output acceptance remain unverified. Sale plus partial payment in one utterance remains unsupported.

## Product requirement verification update (2026-11-29)

The latest implementation adds an explicit receipt field to a pending SALE draft. If an utterance has a sale and a receipt cue, the interpreter classifies those amounts separately, requires clarification when the receipt amount is absent/ambiguous, and refuses a receipt greater than the sale. Confirmation persists a single sale plus an explicitly stated customer receipt and allocation atomically. Automated tests verify partial/full/no receipt, balance calculation, retry idempotency, ambiguity, and Gujarati/Hindi parser fixtures.

The voice composer submits final recognition output once per active session; stopping or changing language invalidates that session. Transcript completion never confirms. Read-back is generated from the pending draft; all edits require renewed explicit confirmation.

Current extraction is bounded and browser speech is device-dependent. Live Gujarati/Hindi microphone and speech-output acceptance, noisy-environment handling, and full PostgreSQL voice workflow are not established here.

## Latest evidence update (2026-11-30)

PostgreSQL integration passed against a disposable isolated PostgreSQL database on the final backend code. The full suite is 122 passed / 1 opt-in test skipped in its default configuration; frontend is 60 passed and the production build succeeds. The integration run did not touch the existing application database. Live Docker health was checked and only frontend/backend were rebuilt; the current PostgreSQL container and named volume were preserved. Physical microphone/audio and four-viewport Windows Chrome checks remain NOT TESTED, so the whole product is not ready for multilingual voice acceptance.
# Language scope clarification (2026-11-29)

Current product scope is Gujarati (gu-IN), Hindi (hi-IN), and Indian English (en-IN). Marathi and Hinglish are not supported; older mentions are superseded. Locale options configure browser recognition only and do not establish live recognition or TTS support. Transaction interpretation remains bounded and requires review and explicit confirmation before persistence.



## Reliability audit addendum (2026-11-29)

Voice entry supports bounded commands in Gujarati (gu-IN), Hindi (hi-IN) and Indian English (en-IN). Canonical drafts keep integer paise, source transcript and locale metadata, product details, and matched or unresolved party data. The exact Hindi amount-first receipt phrase now normalizes to the same customer-receipt path without changing its amount. Unknown entities/products remain review items; receipt classification remains an explicit user choice. Parser fixtures do not prove microphone accuracy or audible speech availability. See the current root-cause and evidence table in IMPLEMENTATION_STATUS.md.

