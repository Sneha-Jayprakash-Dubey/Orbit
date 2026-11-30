# ORBIT Submission Acceptance Report

Audit date: 2026-11-28

## Follow-up verification (2026-11-29)

- The frontend composer callback now has regression assertions for edited command text, selected language and locale, and preservation of the original recognized transcript. This fixed two stale tests without reducing assertions.
- Transaction History now searches transaction type, date, description, customer, supplier, product name and amount; it also filters by transaction type and business date. Saved item rows show product, quantity, unit and line total.
- The Vite development server now proxies `/api` to FastAPI without rewriting the request host, preserving the backend same-origin checks. The HTML declares an empty data favicon to avoid a missing-favicon request.
- Headless Chrome registration, typed expense interpretation, draft review, explicit confirmation and History display passed against a disposable temporary SQLite database. No existing ORBIT database was used.
- History and the dashboard were checked at 390px, 768px, 1036px and 1440px. `document.documentElement.scrollWidth` matched `clientWidth` at all four widths after fixing a 768px header overflow.
- Browser console showed no errors during the authenticated draft and history flow. Initial unauthenticated `/api/auth/me` requests returned expected 401 responses before registration.
- This workspace has no Whisper dependency or model files. Backend tests cover constrained, deterministic phrase normalization for English, Hindi, Gujarati, Marathi and Hinglish; live microphone language accuracy remains established only for English in the 2026-11-28 Chrome run.
- Vite test/build and Python API/migration tests were rerun; see final counts below. Docker Compose configuration parses, but the Docker daemon is unavailable, so container health and volume persistence were not rerun.
- Runtime configuration now defaults to PostgreSQL, Compose provisions PostgreSQL for development/production, login throttling uses the PostgreSQL upsert dialect, and append-only guards use PostgreSQL triggers. psycopg is installed. The optional live PostgreSQL integration test is present but skipped unless `ORBIT_TEST_POSTGRES_URL` points to a dedicated test database.
- PostgreSQL connectivity and the PostgreSQL-backed auth/transaction integration test are **NOT VERIFIED**: port 5432 has no listener, and the installed Docker Desktop service cannot be opened/started in this environment. No PostgreSQL database or prior SQLite database file was found in the workspace. The SQLite import profile preserves the named legacy volume and makes a timestamped backup before copying.

## Checklist

### Voice blocker audit and repair (2026-11-28)

- Before repair, the authenticated `POST /api/voice/interpret` request with `{ "transcript": "We got Rs 1000 from Asha stores.", "locale": "en-IN" }` returned HTTP 200 and `{ "intent": null, "parse_status": "UNSUPPORTED", "ambiguities": [{ "reason": "unsupported_command_structure" }] }`. The parser recognized `got a payment` but not `got Rs <amount> from`; this was an English grammar gap, not an authentication or HTTP failure.
- The UI converted that unsupported structure into an English-only language message. It now distinguishes unsupported non-English text from an unrecognized transaction structure.
- Hinglish was in the source list but shared the `hi-IN` option value with Hindi. The browser `<select>` could not retain Hinglish as its distinct visible selection; unique UI keys now map Hindi and Hinglish to browser locale `hi-IN`.
- After repair, the same request returns HTTP 200 with `intent=CUSTOMER_RECEIPT`, `amount_paise=100000`, and a proposed Asha Stores customer. It has no date and requires explicit remainder classification. Interpretation itself creates no financial record.
- The exact receipt request returns HTTP 200, `CUSTOMER_RECEIPT`, `amount_paise=100000`, and proposes an unregistered customer. A validation gap that required an existing party ID despite a proposed customer was fixed; the explicit-review regression confirms that the customer and payment are created atomically after date and remainder classification are supplied.
- The sale quantity bug came from the proposed-product payload retaining only name and unit, plus `ItemInput` and SQLite requiring a positive per-unit rate. The interpreter now preserves `quantity_milli=2000` and explicit `line_total_paise=120000` in the proposal. The database item accepts a nullable rate and saves the explicit total; no rate is derived. Draft review shows and edits the quantity, total, and proposed product. Confirmation still checks stock and requires a business date.
- A SQLite migration backs up the database before rebuilding the item table. Regression coverage verifies previous item rows and stock-movement references survive, nullable unit price works, and the backup contains prior data.

### 1. Implemented and verified

- All five financial intents are parsed and saved through explicit drafts: sale, purchase, expense, customer receipt and supplier payment.
- Integer-paise parsing, validation, reconciliation, allocations, advances, reversals, stock movements, audit events and confirmation idempotency are covered by backend tests.
- Registration, login, logout, password hashing, persistent sessions, membership checks and cross-business denial are implemented. Multiple memberships now require an explicit business selection.
- Cookie mode is environment-aware (`Secure` in production mode, disabled for local HTTP). CSRF double-submit validation, same-origin checks, database-backed login throttling (five failures per account per 15 minutes), and server-side least-privilege staff checks passed focused SQLite tests. The PostgreSQL dialect-specific upsert awaits live integration validation.
- Customers, suppliers, products, services, categories, units and stores are business-scoped. New businesses start empty; walk-in sales need no customer record.
- A legacy database migration creates a backup before backfilling ownership. A migration test checks the backup, row preservation and repeat startup.
- Editable drafts, explicit confirmation, cancellation, entity review and exact paise display have frontend test coverage.
- Backend, frontend and production build completed successfully after the final code changes.
- Isolated Docker Compose build and health checks passed on port `18083`; both services reported healthy, frontend returned HTTP 200, and `/api/health` returned `{"status":"ok","database":"ok"}`.
- Live English voice run completed with fictional data. The sale was confirmed through the visible UI confirmation button. The microphone-generated receipt draft was updated with the user-selected date and UNALLOCATED classification, then explicitly confirmed through the authenticated same-origin API; it was not confirmed via the visible UI button.

### 2. Implemented but not fully verified

- The browser Web Speech API is wired to locale choices `en-IN`, `hi-IN`, `gu-IN`, and `mr-IN`; Hinglish uses `hi-IN`. In the final browser run, actual English speech generated drafts. A locale configuration probe passed `en-IN`, `hi-IN`, `gu-IN`, `mr-IN`, and `hi-IN` to the browser recognition constructor. No intended speech command was tested in other languages.
- The 30-day session expiry, logout revocation, CSRF failures, login rate limiting and staff restrictions now have direct regression tests.
- Responsive CSS and accessible controls are present. Live Chrome was checked at 390px and 1440px; both widths had no horizontal overflow on Payments. At the initial 1036px browser width, History showed 45px of horizontal overflow.
- Interface and spoken-language preferences are saved, but the interface remains English and the transaction parser accepts English commands only.

### 3. Partially implemented

- English live microphone workflow reached persisted records. The sale was confirmed in the UI and appeared in history. The microphone-generated receipt was explicitly confirmed through same-origin API after date and remainder choices and appeared in Payments. Receipt confirmation via the UI button was not exercised.
- Entity clarification and proposals work for supported English text. Script-aware entity matching and mixed-language intent/amount/date parsing are absent.
- Security controls have focused tests. Production HTTPS/reverse-proxy behavior and an independent security review remain unverified.
- Final voice acceptance used isolated Compose project `orbit-voice-final-20261128` on port `18083`, with a dedicated persistent volume; existing project data was left untouched.

### 4. Missing

- A bundled, checksum-verified multilingual speech model and offline recognition path.
- A retained, consented speech corpus for repeatable testing. The live checks used fictional spoken content; raw audio was not recorded or retained.
- Hindi, Gujarati, Marathi and Hinglish interpretation and end-to-end speech workflows. Locale selection only configures browser recognition and is not interpretation support.
- Verified locale selection is not the same as multilingual transcript interpretation; the transaction parser remains English-only.
- A clean-clone check. The supplied workspace has no `.git` repository metadata, so Git status and clean-clone verification were unavailable.

## Test and build results

- Backend: **96 passed, 1 skipped** (`python -m pytest -q --basetemp=../.pytest-tmp-postgres-final --tb=short -p no:cacheprovider`). The skipped test is the live PostgreSQL integration test because no PG test URL/server is available.
- Frontend: **29 passed across 9 files** (`npm test`).
- Production build: **passed** (`npm run build`, TypeScript and Vite production build).
- PostgreSQL configuration: psycopg driver installed; default engine is PostgreSQL. PostgreSQL URL construction, SQLAlchemy dialect selection, Compose configuration, migration-copy safeguards, and migration command help were verified. No live database operation was possible.
- PostgreSQL driver: `psycopg[binary]==3.2.6`; runtime schema creation and trigger install are implemented but not live-tested here.
- Database migration: backup, ownership backfill, row preservation and repeat startup test passed.
- API integration: fictional registration, login, `SALE` interpretation, ready draft, explicit confirmation, duplicate-confirm retry, logout revocation, and persistence after backend restart passed.
- Docker Compose: isolated project `orbit-voice-final-20261128` built; both services were healthy, frontend returned HTTP 200, API health returned `{"status":"ok","database":"ok"}` on port 18083, and `docker compose config --quiet` passed. The isolated volume was preserved.
- Browser: live Chrome at 390x844 and 1440x900. Locale options rendered; Payments had no horizontal overflow at either viewport. History had 45px overflow at the initial 1036px width.
- English receipt microphone: actual transcript produced a `CUSTOMER_RECEIPT` draft for ₹1,000 with proposed Asha Stores. After date `2026-11-28` and `UNALLOCATED` were supplied, explicit same-origin API confirmation saved exactly one payment; Payments history showed it.
- English sale microphone: transcript `sold 2 kg of Kaju Katli for 1200₹`; draft showed proposed Kaju Katli, quantity 2.000 kg, total ₹1,200 and no invented unit price. After date `2026-11-28`, the visible confirmation button saved exactly one sale; transaction history showed it.
- Confirmation distinction: sale used the visible UI button. Receipt used the authenticated same-origin browser API after reviewing the original microphone draft and filling missing fields; receipt UI-button confirmation is not verified.
- No raw audio was recorded or retained. A locale probe emitted an unintended ambient transcript; it was not submitted or treated as evidence.
- Clean-clone verification: NOT TESTED because this workspace has no `.git` metadata.

## Speech recognition results

The implementation uses browser `SpeechRecognition`/`webkitSpeechRecognition`. The selector exposes English `en-IN`, Hindi `hi-IN`, Gujarati `gu-IN`, Marathi `mr-IN`, and Hinglish `hi-IN`. A browser constructor probe verified these configured values; Hindi and Hinglish share the browser locale while remaining distinct selector options. Locale configuration is separate from interpretation. No model is bundled. Browser providers may process audio using their own network service; offline behavior is unknown. ORBIT receives transcript text only, not raw audio.

| Language or condition | Live recognition result |
|---|---|
| Hindi | Option visible/selectable; locale configured as `hi-IN`; intended speech command, interpretation, draft and confirmation: NOT TESTED |
| Gujarati | Option visible/selectable; locale configured as `gu-IN`; intended speech command, interpretation, draft and confirmation: NOT TESTED |
| Marathi | Option visible/selectable; locale configured as `mr-IN`; intended speech command, interpretation, draft and confirmation: NOT TESTED |
| English | Option visible/selectable; locale configured as `en-IN`; receipt and sale were spoken, transcribed and drafted. Sale confirmed in UI and visible in history; receipt API-confirmed after review and visible in Payments. |
| Hinglish/code-switching | Option visible/selectable; locale configured as `hi-IN`; interpretation, draft and confirmation: NOT TESTED |
| Background noise | NOT TESTED |

English speech included fictional amount and product/counterparty names. The sale transcript included the amount with a rupee symbol. Other-language product, supplier and date speech, code-switching, and noisy conditions were not validated. No accuracy percentage is available.

No recognition accuracy or offline claim is made.

Mobile workflow screenshots: [business picker](../screenshots/orbit-browser-business-picker.png), [editable draft](../screenshots/orbit-browser-draft-review.png), and [confirmed history](../screenshots/orbit-browser-confirmed-history.png). They use fictional account, business and transaction data.

## Security and tenancy

- Passwords use salted PBKDF2-HMAC-SHA256 with 240,000 iterations. Session tokens are random and only their SHA-256 hashes are stored. Source review and live registration/login/logout checks passed.
- Session cookies are HttpOnly, SameSite=Lax and 30-day. `Secure` is set when `ORBIT_ENV=production` or `ORBIT_COOKIE_SECURE=true`, and omitted for local HTTP development. Mutations with a session cookie require the readable double-submit CSRF cookie value in `X-CSRF-Token`; cross-site fetch requests and mismatched origins are rejected. Focused tests cover missing/invalid tokens and cross-origin attempts.
- Login is rate-limited to five failed attempts per account in 15 minutes. Failed-attempt windows are stored in SQLite, survive app restart and return 429 with `Retry-After`.
- Every business-owned route resolves a server-side membership. Cross-business access denial and explicit multi-business selection have test coverage.
- New accounts receive an empty business and no membership in `demo-business`. Legacy data is assigned to that separate business by the tested backup-and-backfill migration.
- Owners manage business setup, memberships, entities, and proposed corrections/reversals. Staff can read business data and create/edit/confirm/cancel ordinary transaction drafts; server routes reject staff entity management and action approval. Legacy `write` memberships retain transaction-draft access only.
- The local demo has no TLS termination. Production must provide HTTPS and preserve the public Host when proxying; the Compose Nginx configuration now forwards the original Host including port. Production proxy behavior was not tested over HTTPS and this is not an independent production security review.

## Financial integrity

- Monetary values are stored as integer paise. Transaction parsing, calculations, formatting, line totals, allocations and reversals use integer arithmetic or exact decimal strings; no floating-point financial calculation is intended.
- Sales, purchases, expenses, receipts and supplier payments remain separate. Partial allocations, advances and explicitly unallocated payments are represented separately.
- Draft confirmation revalidates current values; duplicate retries do not create another record. Corrections and reversals preserve the original history; stock and audit movements are append-only through application/database controls.
- Backend tests cover invalid amounts, unresolved item totals, party mismatch, over-allocation, duplicate release, stale proposals, stock constraints, rollback and audit immutability.

## Final readiness verdict

**Not ready for a PostgreSQL-backed hackathon acceptance sign-off yet.** The application now defaults to PostgreSQL and the Compose stack provisions PostgreSQL, but this environment could not start a PostgreSQL service, so actual connection, PostgreSQL migrations/triggers, PostgreSQL authentication writes, and PostgreSQL transaction persistence remain unverified. The project also lacks versioned Alembic schema migrations; interface localization and non-English live microphone workflows remain incomplete or unverified.

## Exact changed files

- `backend/app/main.py`
- `backend/app/models.py`
- `backend/tests/test_workflow.py`
- `frontend/src/App.tsx`
- `frontend/src/components/AuthSetup.tsx`
- `frontend/src/components/AuthSetup.test.tsx`
- `frontend/src/components/EntityManager.tsx`
- `frontend/src/components/EntityManager.test.tsx`
- `frontend/src/components/DraftReview.tsx`
- `frontend/src/components/TransactionHistory.tsx`
- `frontend/src/components/TransactionHistory.test.tsx`
- `frontend/src/components/VoiceComposer.tsx`
- `frontend/src/components/VoiceComposer.test.tsx`
- `frontend/src/services/apiClient.ts`
- `frontend/src/utils/exactDecimal.ts`
- `frontend/src/utils/exactDecimal.test.ts`
- `frontend/src/styles.css`
- `frontend/nginx.conf`
- `.env.example`
- `docker-compose.yml`
- `README.md`
- `docs/MVP_SPEC.md`
- `docs/SUBMISSION_ACCEPTANCE_REPORT.md`
- `docs/PITCH_DECK_CONTENT.md`
- `screenshots/orbit-browser-business-picker.png`
- `screenshots/orbit-browser-draft-review.png`
- `screenshots/orbit-browser-confirmed-history.png`

## Startup and verification commands

From the repository root:

```powershell
docker compose up --build
docker compose ps
curl.exe http://localhost:8080/api/health
```

If port `8080` is occupied, set `HOST_PORT=18080` in the environment before starting and use `http://localhost:18080`. Stop containers without deleting saved data with `docker compose down`; do not add `-v` for the demo volume.

Backend tests:

```powershell
Set-Location backend
python -m pytest -q
```

Frontend tests and build:

```powershell
Set-Location frontend
npm test
npm run build
```

## Remaining blockers and status

English microphone drafts reached saved records. Sale confirmation was performed through the UI; receipt was confirmed through the same-origin API after review. Hindi, Gujarati, Marathi and Hinglish interpretation remain unsupported. Background-noise speech, clean-clone verification and production HTTPS proxy behavior remain outstanding. Security unit/API controls passed, but production security is not claimed. History at 1036px had horizontal overflow; 390px and 1440px Payments checks passed.

**NOT READY**



## Current documentation crosswalk (2026-11-29)

This is a dated verification record, not a current sign-off. It preserves the original 2026-11-28 run and 2026-11-29 follow-up; later sections include statements superseded by subsequent code/configuration or decisions (including SQLite wording and language support). See [current implementation status](IMPLEMENTATION_STATUS.md), [decision log](14_PRODUCT_DECISION_LOG.md), and [testing gates](11_TESTING_AND_ACCEPTANCE_CRITERIA.md). Historical test results do not establish live PostgreSQL or multilingual microphone verification.
# Current final verification — 2026-11-30

This section is the current sign-off and supersedes conflicting readiness statements in the dated historical notes below. The repository has no `.git` directory, so there is no trustworthy Git diff or status history to separate prior session edits from pre-existing files. No repository history was initialized. Only the workspace files listed here were touched during this continuation.

## Executive summary

The existing ORBIT prototype was audited and continued. Financial corrections, including payment correction and allocation carry-forward, now have focused regression coverage; authenticated Business Assistant balance queries were corrected; the mic/TTS lifecycle and 1036px overflow were repaired. A typed transaction was saved through the real browser UI and then queried from persisted data in Business Assistant. An isolated Compose stack, app page, and health endpoint were verified. README, demo plan and pitch materials were prepared; the PDF is 13 pages and 176,834 bytes.

**Verdict: READY WITH DOCUMENTED LIMITATIONS.** The prototype is suitable for a carefully qualified hackathon demonstration. It is not evidence of a live multilingual voice workflow, a complete accounting system, or production deployment. The user's strict voice uncertainty is unresolved because no physical microphone interaction was performed. Unpaid-expense liabilities are not represented in the data model.

## Audit and change accounting

- Workspace: frontend React/TypeScript/Vite, backend FastAPI/Pydantic/SQLAlchemy, PostgreSQL runtime via Compose, SQLite isolated automated tests, Alembic migration/configuration code, and API/UI tests. Existing docs and environment configuration were inspected.
- Git: `git status --short` failed because this directory is not a Git repository; `.git` is absent. Consequently, pre-existing uncommitted changes and a complete historical file diff cannot be established. No reset, initialization, commit, push, or database reset was performed.
- Existing user data: test runs use isolated SQLite temporary directories; the browser and Compose acceptance flow used a separate fictional business and separate Compose project/volume. Host port 8080 was occupied and left untouched; acceptance Compose used 18080. No existing business records were removed or overwritten.
- Files edited or created in this continuation: `backend/app/services.py`, `backend/app/main.py`, `backend/tests/test_workflow.py`, `frontend/src/components/TransactionHistory.tsx`, `frontend/src/components/TransactionHistory.test.tsx`, `frontend/src/components/BusinessAssistant.tsx`, `frontend/src/components/BusinessAssistant.test.tsx`, `frontend/src/components/VoiceComposer.tsx`, `frontend/src/services/voiceService.ts`, `frontend/src/services/voiceService.test.ts`, `frontend/src/App.tsx`, `frontend/src/types.ts`, `frontend/src/styles.css`, `README.md`, `docs/PITCH_DECK_CONTENT.md`, `docs/DEMO_PLAN.md`, `docs/ORBIT_Pitch_Deck.html`, `docs/ORBIT_Pitch_Deck.pdf`, `frontend/scripts/browser-smoke.mjs`, `frontend/scripts/browser-responsive-smoke.mjs`, `frontend/scripts/browser-assistant-smoke.mjs`, and `frontend/scripts/print-pitch-deck.mjs`. Browser screenshots were also generated under `screenshots/`. These are task edits; repository-wide prior-session attribution is unavailable.
- Database schema/data: no database schema changes in this continuation and no production database touched. Test database content was isolated.

## Implemented and verified

- Transaction correction uses versioned proposals, replacement records and preserved originals. Payment corrections now preserve active allocation links, carry forward amounts deterministically when the corrected payment is lower, and are idempotent on retry. Reversal remains append-only and excluded from active balances.
- Backend financial regressions cover customer receipt correction/reversal, supplier payment correction/reversal, allocation release/reapplication, partial and full allocation, advances/unallocated receipts, supplier bill/payment balances, standalone supplier payment, expense totals and rollback/security constraints.
- The Assistant's customer receivable/supplier payable responses now use active backend allocations and skip reversed records for each transaction type. It is authenticated, read-only and business-scoped. An isolated browser query for “How much did I spend today?” returned ₹350.00, its date range, methodology and one persisted EXPENSE supporting row from the isolated saved record.
- Before microphone capture, pending/current speech synthesis is cancelled and the app no longer speaks the “listening” prompt into the microphone. This repairs a capture lifecycle risk; it does not establish actual device microphone recognition.
- Responsive browser checks covered Home, Transactions, Payments, Business Assistant, Inventory, Entities, Settings and History at 390, 768, 1036 and 1440 pixels. No document-level horizontal overflow remained after the header fix.
- README, a 2:45 demo script/checklist and a 13-page pitch deck were prepared. The deck uses MoSPI ASUSE 2023–24 establishment estimates as contextual market evidence and clearly labels its proxy/assumptions; it makes no traction, pricing, partnership or revenue claims.

## Verification record

| Area | Exact command or method | Result |
|---|---|---|
| Full backend suite | From `backend`: `python -m pytest tests -q -p no:cacheprovider --basetemp .pytest-tmp-finalacceptance` | **129 passed, 1 skipped in 101.49s.** The skip is the opt-in PostgreSQL integration test requiring a dedicated `ORBIT_TEST_POSTGRES_URL`; no PostgreSQL-backed integration run is claimed. |
| Focused backend financial/assistant suite | From `backend`: `python -m pytest tests/test_workflow.py -q -p no:cacheprovider --basetemp .pytest-tmp-signoff -k "payment_correction or receivable_payable or reversing_allocated_payment or business_assistant"` | **5 passed, 122 deselected in 11.22s.** |
| Full frontend suite | From `frontend`: `npm test` | **64 passed, 0 failed**, 12 test files, 6.03s. An earlier concurrent run had 4 timing timeouts; this final serial run passed all tests. |
| Focused frontend suite | From `frontend`: `npm test -- --run src/services/voiceService.test.ts src/components/VoiceComposer.test.tsx src/components/BusinessAssistant.test.tsx src/components/TransactionHistory.test.tsx` | **27 passed**, 4 files, 2.37s. |
| Production frontend build | From `frontend`: `npm run build` | **Passed** after final CSS change; TypeScript and Vite production build completed in 1.27s. |
| Browser transaction flow | Headless Chrome at isolated Compose URL; register fictional account, enter expense, review, confirm, inspect recent history | **Passed for typed input.** Backend success was shown before saved-record success. No microphone was used. |
| Browser Business Assistant | `node frontend/scripts/browser-assistant-smoke.mjs` | **Passed.** Persisted ₹350.00 expense, date range, method and a supporting row displayed. |
| Responsive UI | `node frontend/scripts/browser-responsive-smoke.mjs` | **Passed:** 8 screens × 4 viewport widths, no page-level horizontal overflow. |
| Docker Compose | `HOST_PORT=18080` and `docker compose -p orbit-submission-acceptance up --build -d`; HTTP checks and container health | **Passed in the isolated acceptance project:** frontend, backend and PostgreSQL healthy; app returned HTTP 200/title ORBIT; `/api/health` returned `{"status":"ok","database":"ok"}`. Port 8080 and its pre-existing service were not touched. |
| Compose configuration | `docker compose config -q` | **Passed.** |
| Secret-pattern review | Pattern scan of backend/frontend source, tests, scripts and docs; `.env.example` reviewed | **No matching provider/private-key patterns; no root `.env` file present.** This is a targeted scan, not a guarantee against every secret format. |
| Deck PDF | Chrome DevTools `Page.printToPDF` via `frontend/scripts/print-pitch-deck.mjs`; `pypdf` inspection | **Passed:** 13 pages, 176,834 bytes (<10 MB). |

The 4 timeout failures in the concurrent frontend run were transient test timing failures in AuthSetup, EntityManager and App tests. They were not hidden: the complete frontend suite was rerun serially and passed 64/64. One sandboxed focused Vitest invocation also failed before test collection with esbuild `Cannot read directory "../../../..": Access is denied` while loading `vite.config.ts`; the same exact command succeeded when rerun with approved workspace access (27/27). No test was added against an existing database.

## Financial scenario results

| Scenario | Result | Evidence / limitation |
|---|---|---|
| Sale ₹5,000, receipt ₹2,000 → receivable ₹3,000 | PASS | Isolated backend regression. |
| Correct receipt ₹2,000 → ₹1,500 → receivable ₹3,500 | PASS | Replacement carries only ₹1,500 allocation; original/audit retained. |
| Sale ₹5,000, fully allocated receipt ₹5,000 → ₹0 | PASS | Isolated backend regression. |
| Correct allocated receipt ₹5,000 → ₹4,000 → receivable ₹1,000 | PASS | Allocation carry-forward bounded by replacement amount. |
| Unallocated customer receipt is not receivable | PASS | Separate unallocated balance classification. |
| Customer advance is not receivable | PASS | Advance classification and assistant calculations covered. |
| Supplier bill ₹4,000, payment ₹1,500 → payable ₹2,500 | PASS | Isolated backend regression. |
| Correct supplier payment ₹1,500 → ₹1,000 → payable ₹3,000 | PASS | Replacement and active allocation recalculation covered. |
| Unpaid expense ₹350 → payable ₹350 | FAIL | Expense records have no paid/unpaid status or supplier/payee obligation model. Assistant explicitly clarifies this is unavailable; do not represent expense sum as payable. |
| Supplier payment without supplier bill creates no debt | PASS | No standalone supplier debt created. |
| Reverse customer receipt restores corresponding receivable | PASS | Original remains in history; reversal releases active allocation. |
| Reverse supplier payment restores corresponding payable | PASS | Original remains in history; reversal releases active allocation. |

## Acceptance matrix

| Requirement | Implemented | Automated test | Manual verification | Result |
|---|---|---|---|---|
| Payment correction, append-only history and allocation recalculation | Yes | Backend workflow suite | Isolated UI correction controls inspected | PASS |
| Receivables/payables and active reversal handling | Yes for modeled sales, purchases and allocations | Backend financial suite | Assistant persisted expense query and history UI checked | PASS |
| Unpaid expense obligation/payable | No | Clarification behavior tested | Data model inspected | FAIL |
| Business isolation, authenticated queries, correction validation/idempotence | Yes | Backend suite includes scope, stale, invalid and duplicate cases | No production security assessment | PASS |
| Voice command parser and review-before-save | Yes, bounded commands | Frontend/backend mocked/parser and API tests | Typed full browser flow persisted | PASS |
| Real microphone-to-persisted record | Device capability not established | Speech APIs mocked in tests | No actual microphone used in this run | NOT VERIFIED |
| en-IN, hi-IN, gu-IN live recognition | Locale selection exists; browser/provider dependent | Parser/unit coverage is not live recognition | None for physical speech | NOT VERIFIED |
| Separate Business Assistant, persisted data, evidence and business scope | Yes for supported deterministic intents | Backend tests + UI test | Real browser returned saved expense total, date and source row | PASS |
| Arbitrary language/date-range natural-language questions and full Hindi/Gujarati interaction | Partial bounded routes/localized subset only | Limited route/UI coverage | Not fully exercised | NOT VERIFIED |
| Display language throughout the entire application | Partial; screens remain mostly English | Some localized component tests | No complete Hindi/Gujarati walkthrough | FAIL |
| Responsive core navigation/screens at requested sizes | Yes | Not a dedicated automated unit suite | Browser sweep 8 screens × 4 sizes | PASS |
| Compose startup, main screen and health endpoint without `.env` or API key | Yes in local prototype mode | Not an automated test | Isolated Docker Compose at port 18080 | PASS |
| PostgreSQL migrations/integration test against dedicated disposable DB | Code exists | One opt-in test skipped | Compose Postgres health verified, but direct integration suite not run | NOT VERIFIED |
| README, .env.example and demo instructions | Yes | N/A | Reviewed | PASS |
| Pitch deck page/size limits | Yes | `pypdf` page/size inspection | Exported from authored HTML | PASS |
| Public GitHub URL, YouTube URL, live deployment | Not published | N/A | Not performed | NOT APPLICABLE |

## Security, limitations and remaining manual tasks

- Security controls exercised by automated tests include authentication, business membership scoping, CSRF/origin checks, role checks, rate limiting, validation, idempotency, stale-version rejection, and transaction rollback. This is not an independent production security review. Compose's local `trust` database mode is private-network prototype configuration, not a production setting.
- No actual microphone capture, background-noise test, speech recognition error/retry test on a physical device, TTS capture test on hardware, or per-language spoken-input test was performed. Before claiming voice readiness, use the recording checklist in [DEMO_PLAN.md](DEMO_PLAN.md) on the actual demonstration device and record each locale separately.
- Full Hindi/Gujarati display localization is incomplete. Recognition locale controls and parser fixtures do not prove correct recognition or complete translated UI.
- The Assistant supports defined deterministic question patterns only; no arbitrary natural-language model is used. Expenses lack obligations/payment state. The app does not calculate profit, bank reconciliation, supplier-linked expense liabilities or a separate Reports screen.
- PostgreSQL integration test was skipped because no disposable test database URL was configured. Container health does not substitute for exercising the opt-in integration suite against that database.
- Docker acceptance used a separate Compose project and named volume. The containers/network have since been stopped with `docker compose -p orbit-submission-acceptance down`; the named volume `orbit-submission-acceptance_orbit_postgres_data` remains intact. No existing local database or volume was deleted.
- No GitHub publication, YouTube upload, or external deployment was performed. Public repository and video URLs are therefore not ready. Review the generated [pitch deck PDF](ORBIT_Pitch_Deck.pdf), [README](../README.md) and [demo plan](DEMO_PLAN.md) before submission.

## Submission deliverables

- README and Compose startup instructions: present; no `.env` or paid API key needed for local demo.
- `.env.example`: present with placeholder/local-development settings; contains no credential value.
- Pitch deck: [ORBIT_Pitch_Deck.pdf](ORBIT_Pitch_Deck.pdf), 13 pages, 176,834 bytes.
- Demo recording checklist and script (under 3 minutes): [DEMO_PLAN.md](DEMO_PLAN.md).
- GitHub URL: not published/not available. YouTube URL: not recorded/not available. Live deployment: none.



## 2026-11-30 ? Low-literacy voice workflow and final local acceptance addendum

This section records the current verification after the ordinary-language transaction UX changes. It supersedes earlier test counts and Docker port references for the work performed in this run. Earlier sections remain as dated history.

### Changes and verified behavior

- Voice entry examples now use ordinary transaction descriptions in English, Hindi and Gujarati. A selected language controls its example commands and ordinary-language intent labels.
- Sales and purchases ask for the real payment state and amount before a draft becomes saveable. The read-back no longer claims that no money was received until the user answers; a known payment amount is included only when present. Backend validation rejects payments above the total.
- Supplier payment copy is separate from customer receipt copy. Supplier payment follow-ups mention a purchase or future purchase only; they do not show customer-advance language.
- Parser fixtures cover the five requested phrases: Hindi supplier payment; Gujarati purchase using ?????? ?????; Gujarati sale using one kilogram and ?????? ?????; English supplier payment; and English sale using ?one kg? and 1250. The tests verify original transcript and language metadata, intent, amount, supplier/product, quantity where stated, draft review state, confirmation, persistence, and derived balance.
- Confirmation of a paid purchase writes the purchase, supplier payment, allocation and audit data in the same database transaction. An isolated regression verifies the supplier payable becomes zero.

### Current test and build evidence

| Suite | Exact command | Result |
|---|---|---|
| Backend | `python -m pytest -q -p no:cacheprovider --tb=short --basetemp .pytest-tmp-voiceux-acceptance` (from `backend`) | **135 passed, 1 skipped in 58.43s.** The skipped case is opt-in PostgreSQL integration requiring a disposable `ORBIT_TEST_POSTGRES_URL`. |
| Focused paid-purchase regression | `python -m pytest tests/test_workflow.py -q -p no:cacheprovider --tb=short --basetemp .pytest-tmp-purchase-link -k paid_purchase_confirmation_creates_linked_supplier_payment_atomically` | **1 passed, 132 deselected.** |
| Frontend | `npm test -- --reporter=dot` (from `frontend`) | **67 passed, 12 files.** |
| Production build | `npm run build` (from `frontend`) | **Passed.** TypeScript and Vite production build completed; JavaScript bundle 303.25 kB (90.10 kB gzip). |
| Isolated Docker Compose | `$env:HOST_PORT='18084'; docker compose -p orbit-low-literacy-check up --build -d` | **Passed.** Frontend, backend and PostgreSQL healthy; the project used a newly created isolated named volume and did not reuse an existing business volume. `GET /` returned HTTP 200 and the ORBIT title; `/api/health` returned `{"status":"ok","database":"ok"}`. |
| Browser workflow | `node scripts/browser-smoke.mjs` and `node scripts/browser-assistant-smoke.mjs` with isolated fictional test credentials and `ORBIT_SMOKE_URL=http://127.0.0.1:18084` | **Passed for typed entry.** Registration, expense review/confirmation and persisted history succeeded; the read-only Assistant returned the saved ?350 expense and supporting record for ?How much did I spend today??. The scripts explicitly did not use a microphone. |
| Responsive browser sweep | `node scripts/browser-responsive-smoke.mjs` with `ORBIT_SCREENSHOT_DIR` inside this workspace | **Passed for page-level horizontal overflow:** Home, Transactions, Payments, Business Assistant, Inventory, Entities, Settings and History were inspected at 390, 768, 1036 and 1440 CSS pixels. Wide tables use contained horizontal scrolling. This is browser inspection, not an automated responsive test suite. |
| PDF | `pypdf` page-count and byte-size inspection of the regenerated final deck | **Passed:** 13 pages, 176,568 bytes. |

The earlier sandboxed Vitest execution failed at startup when esbuild could not access a parent directory. The approved rerun succeeded; it is not counted as an application test failure. During development, one UI assertion initially expected the old transaction label and one read-back assertion expected a payment follow-up; both were corrected to match the intended plain-language behavior. The final full suites above had no failures.

### Final acceptance matrix for this run

| Requirement | Implemented | Automated test | Manual verification | Result |
|---|---|---|---|---|
| Five requested plain-language parser examples, amounts and classification | Yes, bounded patterns | Backend parser/API/workflow suite | Browser did not use those phrases live | PASS |
| Review-before-save and required sale/purchase payment follow-up | Yes | Frontend DraftReview tests and backend incomplete-draft validation | Typed browser save smoke covers explicit confirmation; not every follow-up choice by browser | PASS |
| Paid purchase links a supplier payment and updates payable | Yes | Dedicated isolated allocation regression | Database relationship and dashboard balance asserted in test | PASS |
| Customer receipt vs sale; supplier payment vs purchase; advance/unallocated distinctions | Yes, modeled bounded flows | Backend financial suite and UI tests | Supplier payment UI copy reviewed | PASS |
| Authenticated business isolation and financial recalculation | Yes, existing backend safeguards retained | Backend suite | No production security audit | PASS |
| Real microphone-to-persisted transaction | Not evidenced | Browser speech APIs are mocked in unit tests | No physical microphone interaction in this run | NOT VERIFIED |
| Gujarati, Hindi and Indian English live recognition/TTS accuracy | Not evidenced | Selected parser fixtures pass; they are not speech tests | No per-locale microphone test | NOT VERIFIED |
| Business Assistant on persisted data and supporting record | Yes for defined questions | Backend/UI coverage | Isolated browser returned ?350 with an expense record | PASS |
| Responsive page-level layout at 390/768/1036/1440 | Implemented | No dedicated automated viewport suite | Browser sweep across 8 screens; contained tables scroll horizontally | PASS |
| Compose startup with no `.env` or paid API key | Yes for local prototype config | N/A | Isolated build, health and app screen verified | PASS |
| Clean clone startup | Not available without a published source repository | N/A | Not run | NOT VERIFIED |
| Public GitHub repository and verified public commit | No public target/tool access in this environment | N/A | `gh` CLI is unavailable and there is no remote URL | NOT VERIFIED |
| Public deployment and public URL | Not configured | N/A | No hosting credential or provider target available | NOT VERIFIED |
| YouTube demo URL | Not recorded | N/A | No video uploaded | NOT VERIFIED |
| README, `.env.example`, demo script and pitch deck | Present and updated | PDF page/size inspected | Local docs reviewed | PASS |

### Submission blockers and manual actions

- No GitHub CLI is installed and no intended remote URL or hosting credentials are configured. This workspace originally had no `.git` metadata. No public repository or deployment URL can be verified from this environment. Do not represent local files as published.
- No real microphone, live speech provider, per-language voice recognition, background noise or TTS feedback loop was exercised. Follow `DEMO_PLAN.md` on the actual recording device and capture separate evidence for each language before claiming it.
- The full interface remains partly English; the new examples and key review prompts are localized, not the entire application.
- Clean-clone startup is therefore unverified. Manual sequence after a public repository exists: clone to a fresh directory, confirm no `.env`, run `docker compose up --build`, register a fictional account, create/review/confirm one transaction, query the Assistant, and check browser/backend logs.
- No user database was reset, dropped, truncated or recreated. Automated tests use per-run temporary SQLite databases. Compose used project `orbit-low-literacy-check` and its new volume; the project can be stopped with `docker compose -p orbit-low-literacy-check down` (without `-v`) while preserving that isolated volume.
