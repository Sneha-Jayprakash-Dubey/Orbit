# ORBIT Implementation Status

> **Scope correction (2026-11-29): current supported-language scope is Gujarati (gu-IN), Hindi (hi-IN), and Indian English (en-IN). Marathi and Hinglish have been removed from active selectors and API validation; older rows and reports below are historical and superseded.

**Snapshot date:** 2026-11-29. This is a repository-backed status snapshot, not production certification. Status terms are used as in the requirements: PROPOSED, APPROVED, IN PROGRESS, IMPLEMENTED, TESTED, BLOCKED, DEFERRED. “TESTED” describes repository tests unless an actual external/system test is explicitly named.

## Verified current foundation

| Area | Status | Evidence in repository | Limit |
|---|---|---|---|
| Frontend/backend | TESTED | React + TypeScript + Vite under `frontend/`; FastAPI, Pydantic, SQLAlchemy under `backend/app/`; Compose services in `docker-compose.yml` | Not independently deployment hardened. |
| PostgreSQL | APPROVED / IN PROGRESS | Compose PostgreSQL service, psycopg dependency, runtime URL/config in `backend/app/database.py`, PG integration test in `backend/tests/test_postgres_integration.py` | Dated report says no reachable PG server; integration test skipped. Do not call live connection verified. |
| Schema evolution | IN PROGRESS | Alembic baseline revision; safe schema comparison before stamping unversioned PG databases; PostgreSQL trigger setup; SQLite-to-PG importer | Alembic upgrade/downgrade/schema check passed on disposable SQLite. Live PG migration remains blocked by unavailable Docker engine. |
| Auth/session | TESTED on SQLite test fixtures | Registration/login/logout, PBKDF2, hashed session tokens, 30-day HttpOnly/SameSite cookies, CSRF, login throttling, role checks in `main.py` and tests | PostgreSQL-backed authentication path awaits live PG integration. Production proxy, HTTPS, threat review not verified. |
| Business setup | TESTED | Empty business creation, memberships, business selection and entity CRUD in `test_workflow.py` | Field onboarding usability not validated. |
| Transactions | TESTED on SQLite fixtures | Five intents, draft/review/confirm, idempotency, balances/allocations, inventory gates, append-only event tests in `test_workflow.py` | PostgreSQL execution path not live verified; no customer usage evidence. |
| Financial representation | TESTED | Integer paise and milli quantities; validation, conflict handling, item reconciliation and rollback tests | Only currently modeled currency is INR; domain coverage needs user validation. |
| Voice extraction | TESTED, bounded | Current browser choices are en-IN, hi-IN, gu-IN only; parser fixtures do not verify live ASR. |
| Transcript provenance | IMPLEMENTED / TESTED | Original recognized transcript held separately from editable command; locale/language metadata tests | UI localization and language-aware recovery remain incomplete. |
| UI localization | IN PROGRESS | Onboarding seeds a persistent business speech-language preference; Settings and voice composer read/write it; selected language is passed into extraction | Interface, clarification, confirmation, and error copy remain English; do not claim localized UI or multilingual completion. |
| History/search | TESTED | Search/type/date filters and history component/API tests | Verify usability and query load with real data before scale claims. |
| Dashboard | TESTED | Database-derived dashboard totals test and current frontend | Metrics are current app aggregates, not validated decision-support value. |
| Responsive layout | PARTIAL / TESTED | CSS and prior browser/device-size checks recorded in acceptance report | The report records a 1036px history overflow at the time; latest status must be rechecked before claiming all target widths pass. |
| Privacy/audio | PARTIAL | Transcript is retained; no app-managed audio storage or Whisper upload path found; browser provider may process recognition | End-to-end browser/provider data handling requires policy and platform verification. |
| Integrations / export | DEFERRED | No verified connector/import/export feature beyond one-time SQLite migration | SQLite importer is a database migration utility, not a business-software integration. |
| Analytics & conversational queries | DEFERRED | Static dashboard aggregates; no natural-language query path over persisted records found | Query correctness and access control must be designed before adding. |

## Current prototype implementation turn

| Area | Current result | Evidence / remaining boundary |
|---|---|---|
| No-`.env` Compose configuration | TESTED (config only) | `docker compose config` succeeds with no `.env`. Local default is private-network PostgreSQL trust auth; production must set a password and SCRAM auth. Docker daemon is not available, so containers did not start. |
| Alembic migration | IMPLEMENTED / PARTIALLY TESTED | Initial revision creates the current 22 application tables, indexes, constraints, `alembic_version`, and append-only PostgreSQL triggers. PostgreSQL offline SQL generation succeeds; SQLite upgrade/check/downgrade and populated-database downgrade refusal pass. Live PostgreSQL migration is BLOCKED. |
| Fresh SQLite setup | TESTED | `test_empty_business_setup_and_entity_crud` verifies only the registered business exists and its preference remains after app restart/login. Legacy business backfill still runs only for detected old schemas. |
| Speech-language preference | IMPLEMENTED / TESTED | Registration, Settings, and composer preference flow through `business.preferences.recognition_language`; frontend tests cover selection callbacks and onboarding. SQLite API test verifies persistence over app restart. This does not localize app copy. |
| API keys | TESTED (static/startup import) | No API-key references found in app/config; backend app imports with `OPENAI_API_KEY` and `GOOGLE_API_KEY` unset. Actual PostgreSQL-backed server startup is blocked; no external AI API is integrated. |
| Browser E2E / viewports | BLOCKED | API and Vite servers started, but Chrome headless exited without a DevTools endpoint/DOM output. No new browser workflow, 390/768/1036/desktop viewport, or console check is claimed. |
| Live speech | NOT TESTED this turn | No microphone transcript collected for Gujarati or Hindi; historical English result is not current-run evidence. |

Results from the PostgreSQL/migration implementation pass: backend **97 passed, 1 skipped** (PostgreSQL integration); frontend **31 passed** (9 test files); production build passed. The backend includes a test that verifies the Alembic initial migration and prevents downgrade when it would discard database rows. These results cover SQLite-backed unit/API tests and frontend tests; they do not substitute for live PostgreSQL or browser evidence.

## Relevant test map

## Multilingual reliability follow-up (2026-11-29)

| Requirement | Status | Evidence / boundary |
|---|---|---|
| Language scope | IMPLEMENTED | Frontend choices and backend schemas accept en/hi/gu and en-IN/hi-IN/gu-IN only. Old historical references below do not represent active support. |
| Hindi receipt 1,020 and recognition clutter | TESTED (parser/API fixture) | Regression covers exact Hindi “आज आशा स्टोर से हमें 1,020 रुपए मिले हैं” and the reported “मैं सुन रहा हूं आसनसोल से 1020 मिल गए हैं”; unknown Asansol remains proposed, source transcript preserved, amount remains 102000 paise. |
| Gujarati 1,020 and misrecognized name | TESTED (parser/API fixture) | Gujarati receipt fixture resolves only the exact existing customer; “Asha Chor” stays a proposed unknown customer and is not assigned to Asha Stores. |
| Indian English 1,020 receipt | TESTED (parser/API fixture) | “received 1020 from Asha store today” resolves the existing business customer using business-scoped normalized matching. This does not establish live ASR accuracy. |
| Number-word normalization | TESTED (unit/API fixtures) | Bounded Hindi and Gujarati number lexicons normalize common values in currency/unit contexts; original transcript remains separate. Not broad numeric language coverage. |
| Dynamic receipt summary | TESTED (frontend unit) | Summary is generated from the actual draft customer, amount, date and allocation state. Live audible TTS remains NOT TESTED. |
| Stale recognition state | IMPLEMENTED / COMPONENT-TESTED | Session generation invalidates callbacks on stop/language changes; language changes clear transcript state. No real browser microphone was available. |
| Real speech and audio | NOT TESTED | No physical microphone/audio device or installed Gujarati/Hindi voices verified during this run. Browser/device manual acceptance remains required. |

## Latest verification (2026-11-29)

- Backend host suite: **115 passed, 1 skipped** in 214.82 seconds. The skipped test is the opt-in PostgreSQL integration test, executed separately below.
- PostgreSQL: **1 passed** against the isolated orbit_voice_audit_test database. Verified migration/connectivity, registration/session, exact Hindi 1,020 receipt interpretation and customer resolution, no write before draft confirmation, confirmed payment persistence, idempotent retry, rollback probe, and read-after-restart. The live application database orbit was not used by this test.
- Frontend: **51 passed** across 11 files.
- Production build: passed with tsc -b && vite build.
- Compose: docker compose up --build -d succeeded using the existing named PostgreSQL volume. A separate fresh project also started with no .env and a new volume. All services reported healthy; both main pages returned 200 and API health returned database=ok. One isolated PostgreSQL receipt remained after container restart.
- Real microphone, audible Gujarati/Hindi synthesis, noisy-shop behavior, and full physical-device voice correction remain NOT TESTED.

## Desktop and optional Android test setup

- Desktop default: IMPLEMENTED. The frontend port binds to 127.0.0.1:8080; backend and PostgreSQL remain un-published. HTTP health checks are not a full Windows Chrome login/voice walkthrough.
- Optional LAN preview: IMPLEMENTED / HOST-VERIFIED, NOT DEVICE-TESTED. docker-compose.lan.yml added a temporary binding to the machine's current private Wi-Fi IPv4; both that address and localhost returned HTTP 200. The LAN binding was then removed and the default loopback-only mapping restored. Windows Firewall guidance limits any rule to Private profile/local subnet. No public exposure is configured.
- Android: NOT TESTED. HTTP by private IP is not a secure origin; browser microphone capture may not be available. Use the phone only for optional visual/touch/text preview unless a trusted HTTPS setup is independently configured.
- Responsive CSS now raises mobile controls to at least 44px and permits long Indic read-back/source text to wrap. No real browser viewport automation ran in this pass.
- Windows Chrome executable is installed, but its headless invocation did not produce a DOM or screenshot in this environment. Chrome UI login/onboarding, permissions, recognition, speech synthesis, and responsive viewport behavior remain unverified in a browser session.

- `backend/tests/test_workflow.py`: `test_default_database_configuration_uses_postgresql`, `test_language_aware_interpretation_keeps_source_and_extracts_fields`, `test_interpretation_keeps_language_and_recognition_locale_as_separate_metadata`, `test_empty_business_setup_and_entity_crud`, `test_csrf_token_is_required_for_cookie_authenticated_writes`, `test_login_rate_limit_and_valid_login`, `test_expired_and_revoked_sessions_are_rejected`, `test_draft_edit_invalidates_review_and_confirmation_is_idempotent`, `test_multi_transaction_allocation_partial_balance_and_retry_idempotency`, `test_transaction_items_reconcile_and_stock_movement_requires_product_unit`, `test_frontend_visible_dashboard_is_database_derived`, among others.
- `backend/tests/test_postgres_integration.py`: actual PostgreSQL connectivity, schema/trigger, authentication, and transaction flow; opt-in and was skipped without `ORBIT_TEST_POSTGRES_URL` in the recorded run.
- `backend/tests/test_database_migration.py`: SQLite import copy safety, source backup, and non-empty-target refusal.
- `backend/tests/test_schema_migrations.py`: migration upgrade/schema comparison and populated-schema downgrade protection on a disposable SQLite DB; not PostgreSQL execution evidence.
- `frontend/src/App.test.tsx` and component tests: auth, draft review, voice composer, entities, allocation, and history interactions.

## Evidence snapshot from existing acceptance report

The preceding report records backend **96 passed, 1 skipped** and frontend **29 passed**, with production build passed. Its live PostgreSQL integration was skipped; its disposable SQLite browser flow passed. Current-turn test results are in [testing and acceptance](11_TESTING_AND_ACCEPTANCE_CRITERIA.md). Do not treat historical results as evidence of live PostgreSQL or multilingual microphone support.

## Highest-priority implementation work

1. Establish reproducible PostgreSQL integration in local/CI with a dedicated disposable database; verify migrations/triggers, registration/login/session, transaction commit, duplicate retry, and dashboard totals.
2. Add versioned PostgreSQL migrations with backup, rollback, and upgrade tests before schema changes are deployed to data-bearing instances.
3. Define language-level end-to-end acceptance and localize UI, clarification, validation, and errors; measure recognition separately from extraction.
4. Re-test responsive layouts at 390, 768, 1036, and desktop widths using actual browser viewports and record artifacts.
5. Run moderated owner-operated retail validation for both segments; no current customer outcome claim is supported.
6. Complete production deployment/security work: HTTPS/proxy, secrets, backup restore, retention, monitoring, and incident handling.

## Voice-first priority update (2026-11-29)

| Capability | Status | Evidence / limit |
|---|---|---|
| Native-script language choice | IMPLEMENTED / MOCK-TESTED | Gujarati, Hindi, and English options persist through business preferences; language selection is not proof of speech accuracy. |
| Real Gujarati/Hindi recognition | BLOCKED / UNVERIFIED | Browser Web Speech selected-locale path implemented; no real microphone run or target-device locale verification. No English fallback. |
| Spoken output | IMPLEMENTED / UNVERIFIED | Matching browser voice required; no physical device voice-list or audio test. |
| Read-back | IMPLEMENTED / AUTOMATED TESTED | Pending sale summary includes party, product, quantity/unit, total, explicit payment, and derived outstanding amount. Audio playback remains unverified. |
| Voice correction | PARTIALLY IMPLEMENTED / MOCK-TESTED | Pending draft supports correction targets for amount, payment, customer, product, quantity, and proposed-product unit; audio speech remains unverified. |
| Spoken confirmation and persistence | PARTIALLY IMPLEMENTED / MOCK-TESTED | Explicit localized confirm/cancel phrases use existing confirmation API; success speech follows successful API response. Mocked Gujarati flow; live PostgreSQL remains separately blocked. |
| Noise-aware recognition | NOT IMPLEMENTED | No verified denoising or confidence-aware recovery. |
| Sale with partial payment | IMPLEMENTED / SQLITE-API TESTED | Explicit payment amount is separate from sale total; partial/full/absent receipt persistence and idempotent confirmation tests pass. Live PostgreSQL remains unverified. |
| Language-level acceptance | NOT TESTED | No current live speech/output results for Gujarati or Hindi; historical English evidence does not verify the current correction loop. |

Prior voice-pass verification (superseded by the critical transaction workflow follow-up): frontend **36 passed** (11 files), production build passed; backend rerun **97 passed, 1 skipped**. Headless Chrome rendered onboarding at **390×844**; Chrome reported speech-recognition API present but no voices, and Windows audio-device enumeration was empty. No live microphone, audible synthesis, full browser transaction workflow, PostgreSQL connection or container startup is verified.

## Critical transaction workflow follow-up (2026-11-29)

This follow-up supersedes the earlier voice-first note that a sale and its partial receipt could not be represented together.

| Capability | Status | Evidence and boundary |
|---|---|---|
| Sale amount vs receipt parsing | IMPLEMENTED AND VERIFIED (automated tests) | Parser now assigns sale total from sale context and receipt amount only from an explicit receipt cue. Full, partial, absent, multiple, ambiguous, and over-total receipt cases are covered. |
| Confirmed sale with partial/full receipt | IMPLEMENTED AND VERIFIED (SQLite-backed API tests) | Confirmation creates one sale and, only for an explicit receipt, one allocated customer receipt in a single DB transaction. Tests verify outstanding balances and idempotent confirmation. This is not live PostgreSQL evidence. |
| Gujarati/Hindi parser fixtures | IMPLEMENTED AND VERIFIED (parser fixtures only) | Natural phrase fixtures are exercised through normalization and extraction. This does not establish microphone recognition or audio accuracy. |
| Shared visual/spoken review summary | IMPLEMENTED BUT NOT VERIFIED on audio hardware | Both review UI and speech summary derive from the same pending Draft and include party, product, quantity/unit, sale amount, explicit receipt and outstanding amount for sales. |
| Pending-draft corrections | PARTIALLY IMPLEMENTED | Sale amount, explicit payment, customer, product and quantity can update the existing draft; unit edits apply to proposed products. Existing catalog item units remain governed by the catalog unit. Each update is revalidated and must be confirmed again. Correction automation currently covers sale amount and payment amount; manual hardware speech correction remains unverified. |
| Voice command handling | IMPLEMENTED BUT NOT VERIFIED on a real microphone | Final browser recognition results now submit automatically. A later spoken yes/correction/cancel is a separate microphone turn; silence never confirms. Text submission remains available. |
| Real Gujarati/Hindi microphone and speech output | BLOCKED / NOT TESTED | No accessible audio input device was detected; headless Chrome reported zero synthesis voices. Do not claim live language support from parser fixtures. |
| PostgreSQL/Docker integration | BLOCKED | Full suite skipped the opt-in PostgreSQL integration because no test database URL is configured. Docker daemon is unavailable; no live PostgreSQL commit/restart test is claimed. |

Post-change verification: backend 108 passed, 1 skipped; frontend 44 passed across 11 test files; production build passed. No migration or data change was made by this follow-up. The skipped test is live PostgreSQL connectivity/migration/auth/transaction integration. See the final report for exact manual audio and PostgreSQL verification steps.

## Active implementation checklist (2026-11-29)

- [x] Fix sale total vs explicit receipt parsing and validate ambiguous/over-total values.
- [x] Persist explicit partial/full receipt and allocation atomically with confirmed sale; cover idempotent retry.
- [x] Generate spoken and visual sale read-back from one pending draft.
- [x] Submit final browser transcript only after recognition ends; suppress repeat session submission.
- [x] Add accessible native-script core composer labels and visible matching-voice-unavailable fallback.
- [x] Add text correction tests for sale total/payment and draft summary tests for Gujarati/Hindi amounts and fields.
- [x] Complete final full frontend suite/build after lifecycle changes (44 frontend tests passed; production build passed).
- [ ] Verify actual microphone and speech output in Gujarati/Hindi on target Chrome/device (blocked here: no audio input/voices in headless environment).
- [ ] Verify PostgreSQL migration/auth/transaction/restart and clean Compose startup (blocked here: Docker engine not running and PG integration URL absent).
- [ ] Run a real browser transaction E2E and target viewport checks.

Current implementation statuses are evidence-scoped in the table above; no live speech or PostgreSQL acceptance is inferred from mocks, fixtures or build results.

## Language-by-language acceptance snapshot (current)

| Language | Recognition path / real mic |
|---|---|---|---|---|---|
| Gujarati (`gu-IN`) | Browser Web Speech locale is requested; **real microphone NOT TESTED**. | Gujarati normalization and sale/receipt fixtures pass. | Same-draft sale summary fixture covers party, product, quantity/unit, total, payment and balance. Voice selection has mocked code-path coverage; audible output **NOT TESTED**. | App test covers pending sale and payment corrections plus explicit confirmation with mocked API; no live spoken correction. | Sale/receipt atomic persistence and balances tested through SQLite API, but not as a Gujarati live speech workflow or PostgreSQL run. |
| Hindi (`hi-IN`) | Browser Web Speech locale is requested; **real microphone NOT TESTED**. | Hindi normalization and sale/receipt fixtures pass. | Summary fixture covers the required sale fields. Voice selection has mocked code-path coverage; audible output **NOT TESTED**. | Hindi parser control path exists; full Hindi correction/confirmation UI test and live speech are **NOT TESTED**. | General SQLite persistence tests pass; no Hindi-specific live workflow or PostgreSQL run. |
| Indian English (`en-IN`) | Locale selection and mocked recognition lifecycle are tested; current real microphone workflow **NOT TESTED**. Historical English live evidence is not rerun. | Bounded parser fixtures pass. | Matching-voice code-path is tested with a mock; audible output **NOT TESTED**. | General explicit confirmation path is tested; full current hands-free English workflow **NOT TESTED**. | General SQLite persistence tests pass; no live PostgreSQL run. |

## 2026-11-29 - Hindi/Gujarati customer receipt matching fix

- **IMPLEMENTED:** Hindi receipt phrasing with `से`, `ने`, `मिले`, `दिए`, and `प्राप्त हुए` is canonicalized into the existing customer-receipt parser path. Common Gujarati `પાસેથી` and attached `એ` receipt phrasing is also normalized. The original transcript remains the stored source transcript.
- **IMPLEMENTED:** Existing business customer names are matched conservatively across Devanagari/Gujarati transliteration and common singular/plural/silent-e spelling differences. One unique match is selected; multiple matches return explicit customer choices; no match remains a proposed customer that requires review. Interpretation never writes a payment or customer.
- **IMPLEMENTED:** Receipt classification remains unset until the user selects whether the amount is an advance or not yet linked to a sale. Hindi and Gujarati now receive plain-language spoken and visible prompts; technical missing-field names are hidden from the review UI.
- **TESTED:** Backend full suite **115 passed, 1 skipped**. Regression tests cover the provided Hindi sentence and variants, Gujarati variants, unique/unknown/ambiguous customer resolution, original-transcript preservation, and no persistence during interpretation. Frontend **46 passed across 11 files**; production build passed.
- **VERIFIED:** Docker Compose PostgreSQL service was healthy. The PostgreSQL integration test passed against a separate disposable `orbit_voicefix_test` database, including migration/schema check, registration/authentication, receipt interpretation without persistence, explicit classification, confirmed receipt persistence, idempotent transaction retry, and rollback probe. The running application database `orbit` was not used by the integration test.
- **BLOCKED:** No real microphone or audible speech test was run. The regular host backend suite reports its opt-in PostgreSQL case skipped because `ORBIT_TEST_POSTGRES_URL` is not set there; the dedicated isolated Docker invocation passed separately. No migration or existing business data was changed.

None of the languages is classified as fully voice-verified. The mocked provider tests validate client state and locale selection only; they do not validate device recognition accuracy or sound output.

Latest frontend test coverage additionally verifies that a failed confirmation leaves the pending draft visible and does not show success. Backend persistence remains SQLite-test evidence; PostgreSQL failure/rollback behavior awaits the dedicated live integration environment.


## Comprehensive reliability audit (2026-11-29)

The audit found a repeatable gap in the exact Hindi ₹1,250 receipt order. It also found that the parser discarded extracted counterparty text when multiple records matched, and frontend parse-error branches cleared draft state. These are fixed with regression coverage. Product/customer separation, tenant-scoped matching, idempotent confirmation, explicit payment classification, and history/dashboard service tests were already present; they remain bounded parser and SQLite/API evidence.

| Issue | Affected component | Observed behavior | Root cause | Correction | Regression evidence |
|---|---|---|---|---|---|
| रुपए 1250 आशा स्टोर से आज मिले | Hindi normalization and amount extraction | Receipt could be identified but amount absent | Only party-first Hindi receipt patterns were canonicalized | Normalize the amount-first phrase while preserving its source transcript | test_reported_1250_counterparty_commands_keep_canonical_amount_and_entity |
| Unknown or ambiguous party | Entity matching, draft mapping, read-back | Candidate text lost after match attempt | Candidate persisted only for unknowns, not ambiguous matches | Typed counterparty_candidate carries name, entity kind, and match choices | ambiguous counterparty API regression; frontend review/read-back tests |
| Failed interpretation | Frontend draft lifecycle | Existing draft could be cleared | Parse error branches reset draft state | Keep existing state on failed intent/amount parse | Source fix; failed-save draft preservation remains covered |
| Delayed browser voices | Speech synthesis | Empty synchronous voice list immediately reported unavailable | No voiceschanged discovery/retry | Wait briefly for voice enumeration, match locale/language tags, expose retry | voiceService tests; mocked only, actual audio NOT TESTED |
| Saved draft could not be resumed after reload | Draft API and app lifecycle | Draft persisted in the database but only lived in current React state | No authenticated active-draft list endpoint or resume selector | Added business-scoped GET /api/drafts and an explicit Resume list; switching drafts is disabled while a draft is active | active-draft API and App resume tests |
| Example commands | Voice composer and parser | Examples could crowd together or drift from parser grammar | UI examples lacked a consolidated end-to-end check | Keep separate wrapping controls; verify all five through parser-to-ledger workflow | five-intent end-to-end API workflow; responsive browser NOT TESTED |
| Save/history/dashboard concerns | Confirmation API, ledger, aggregation | Zero/error state could be misread as UI formatting | Current service commits transactionally and derives history/summary from records; no current SQLite test establishes persistence defect | Keep transaction path, verify environment-specific PostgreSQL evidence separately | SQLite workflow evidence; PostgreSQL must use isolated test DB |
| Physical ASR/TTS | Browser and device | Live speech behavior unknown | No physical microphone/audio available in automated run | Preserve transcript, typed retry, locale matching and fallback | Physical microphone and audible output NOT TESTED |

Baseline backend: 115 passed, 1 opt-in PostgreSQL test skipped. Baseline frontend: 51 passed. New targeted backend regressions: 13 passed. Final full rerun/build and infrastructure checks are recorded in the latest changelog entry. This checkout has no .git, so tracked-change status cannot be reported. No database reset, volume removal, or migration was run.



## Final audit readiness classification

Overall status: **NOT READY for end-to-end voice/database acceptance in this environment.** Repository automation passes, but the local API/Docker engine and isolated PostgreSQL target were unavailable, and physical microphone/TTS/browser viewport acceptance was not performed.

| Capability | Classification |
|---|---|
| Exact Hindi ₹1,250 amount-first receipt parsing, date and entity match | IMPLEMENTED AND AUTOMATED-TESTED |
| English Asha Store receipt and North Supply purchase parsing | IMPLEMENTED AND AUTOMATED-TESTED |
| Existing Gujarati/Hindi/English bounded parser coverage, number words and product/customer separation | IMPLEMENTED AND AUTOMATED-TESTED (text fixtures) |
| Structured unresolved/ambiguous party preservation and explicit resolution | IMPLEMENTED AND AUTOMATED-TESTED |
| Visual and spoken summary generation from the canonical draft; async voice discovery/fallback/retry code | IMPLEMENTED AND AUTOMATED-TESTED (mocked speech only) |
| Saved-draft listing, explicit resume, edits, confirmation and cancellation | IMPLEMENTED AND AUTOMATED-TESTED (SQLite/API and frontend tests) |
| Five exact English example commands through confirm/history/dashboard | IMPLEMENTED AND AUTOMATED-TESTED (SQLite/API workflow) |
| PostgreSQL confirmation, fresh read, history and dashboard integration in this run | NOT TESTED (no isolated URL; opt-in test skipped) |
| Docker service health and live localhost API in this run | NOT TESTED (Docker engine pipe and local API unavailable); Compose configuration validation passed |
| Physical microphone recognition, audible Gujarati/Hindi/Indian English output, responsive real-browser workflow | NOT TESTED |

Final audit verification: backend **122 passed, 1 skipped** (dedicated PostgreSQL integration unavailable); frontend **56 passed across 11 files**; production build passed; Compose configuration validation passed. Docker service health and local API health were unavailable because the Docker engine pipe and local app were not running. The opt-in PostgreSQL test was separately invoked and skipped. See CHANGELOG.md for commands/results and README.md for manual acceptance steps.

## Current reliability and UI status (2026-11-30)

This dated entry supersedes the 2026-11-29 final-verification paragraph above. The older Docker claim confused sandbox access to the Windows Docker pipe with Docker Desktop being stopped.

| Issue | Affected layer | Confirmed root cause / evidence | Correction and current evidence |
|---|---|---|---|
| Hindi currency-first receipt amount and party | Normalization, parsing, candidate matching | Earlier command order did not canonicalize the `रुपए 1250 … से … मिले` pattern; exact regression now asserts 125000 paise and Asha Store ID. | Existing bounded parser correction retained; backend exact Hindi and English receipt/purchase regression tests pass. |
| Customer/supplier present only in transcript/read-back | Entity extraction and draft mapping | Text display could be built from the candidate while the typed ID/name field was absent; fuzzy matching must not invent an ID. | Canonical candidate representation retains party kind/name and match choices; exact unique business-scoped matches resolve, unknown/ambiguous names stay visible. Parser/API tests cover all three locales and both party kinds. |
| Product phrase included person name | Product and party extraction | Product candidates and party candidates could be conflated at the proposal boundary. | Separate typed product/counterparty fields and explicit proposed-product/entity review; no auto-create. Cross-language parser tests cover product plus party boundaries. |
| Empty transcript and generic interpretation error | Browser recognition and composer state | Empty `onend` reused a generic retry; an intent failure did not distinguish captured-but-unparsed text. | Empty, partial, and unrecognized states now have separate localized copy; original text and its configured recognition locale remain visible/editable. Tests cover empty transcript and preserved failure text. |
| Transcript metadata changed after language switch | Voice session / source metadata | The selector cleared the transcript and submission used the newest picker value. | The transcript retains its source language/locale when the next-session preference changes; stale callbacks remain generation-guarded. Frontend regression covers retained text and metadata. |
| Recognition and speech output preferences conflated | Business preferences, settings, read-back | `recognition_language` also selected the transaction read-back language; spoken-language preferences accepted arbitrary codes. | Added distinct persisted `speech_language` for transaction read-back and separate Settings controls; backend validates recognition, speech, and spoken-language preferences against en/hi/gu. Interface language remains independent. |
| Inventory entity controls looked native | EntityManager styles | Entity tabs/search/form/list had no dedicated styles; global input rules did not supply the ORBIT layout. | Added responsive tab, form, search and list styles, accessible pressed states, visible labels, and focus treatment. Component tests assert the control structure/class hooks; no live viewport run was performed. |
| Entry panel changed layout by screen | App shell and composer | Home used the hero variant while other pages mounted the compact variant. | All pages now mount the same compact reusable composer below their page heading/intro; responsive CSS wraps the same controls. Automated UI tests/build pass; browser viewport test is not available. |
| Older success could accompany a new error | App feedback state | Success and error had independent setters, and navigation retained both. | New error clears success, new notice clears error, and page changes clear stale feedback. Frontend test covers a proposed-product notice followed by draft creation failure. |
| Dashboard amounts/payment allocation looked inconsistent | Database records and aggregation | Current live database contains no SALE records, so there is no eligible outstanding sale to allocate a receipt against. This is a legitimate accounting state, not a reason to fabricate gross sales. | Read-only query found one business, one EXPENSE totaling 35000 paise, two CUSTOMER_RECEIPTs (200000 ADVANCE and 125000 UNALLOCATED), both associated with customer records. The ₹1250 receipt matches an Asha-named record; the ₹2000 advance is linked to a different customer. Non-reversed eligible SALE count is zero. No data was changed. |
| Generic transaction-save failure message | Frontend/API/DB failure path | No current live save failure was reproduced; the message alone does not establish whether validation, auth, or persistence failed. | Existing client preserves the draft on failure and only shows saved after confirmation response. Isolated PostgreSQL test verifies persisted read-back and retry idempotency; an injected PostgreSQL constraint failure verifies rollback and recoverable draft. The original screenshot failure cause remains unconfirmed. |
| Dashboard showed zero sales/purchases with non-zero payment balances | Dashboard accounting semantics | This is consistent with the live ledger: it has no SALE or PURCHASE, one 35000-paise expense and two customer receipts. | Gross activity and payment balances are separate. Read-only data gives sales=0, purchases=0, expenses=35000, receivables=0, advances=200000, unallocated=125000. No accounting classification was changed to force non-zero gross activity. |
| Payments screenshot showed zero records | Historical screenshot vs current state | Supplied `orbit-payments.png` is timestamped 2026-11-28 and shows zero payments; read-only live DB audit on 2026-11-30 found two receipts. The image is a stale snapshot, not evidence of current API response. | Current authenticated Payments UI was not browser-automated. The live API health is good; a manual check is still required to compare the current page records to the database. |
| Docker engine/API status disagreement | Host boundary | Sandbox Docker pipe access failed although host PID 6888 was `com.docker.backend.exe`; read-only `docker compose ps` showed the ORBIT stack healthy. | Rebuilt only frontend/backend from this checkout; final served JS/CSS SHA-256 hashes exactly match `frontend/dist`. Post-build Compose shows all three services healthy; localhost is HTTP 200 and `/api/health` reports database ok. PostgreSQL container and named volume were not recreated. |

### Current automated and live evidence

| Capability | Classification | Evidence / limit |
|---|---|---|
| Parser, amount normalization, entity candidate preservation, product/party separation, five intent workflows | IMPLEMENTED AND AUTOMATED-TESTED | Backend suite: 122 passed, 1 default-suite opt-in skip. The five examples run through draft confirmation, history and dashboard in isolated SQLite API fixtures. |
| Empty/partial/failed transcript states, transcript metadata across language switches, speech/read-back preference separation, error/notice lifecycle | IMPLEMENTED AND AUTOMATED-TESTED | Frontend: 60 passed across 11 files; backend validates speech preference values. Browser APIs are mocked. |
| Entity/inventory styles, consistent universal composer, focus/labels/responsive CSS | IMPLEMENTED AND AUTOMATED-TESTED | DOM tests and production build pass. 390/768/1036/1440 browser viewport checks were not run. |
| PostgreSQL transaction workflow and read-after-write | IMPLEMENTED AND LIVE-VERIFIED | `test_postgresql_connectivity_migration_auth_and_transaction_flow`: 1 passed against a disposable PostgreSQL 16 container on localhost. That container had no volume and was stopped/auto-removed after the test. Includes commit, retry idempotency, history/summary, rollback, and new-engine read-back. |
| Current Compose stack and API health | IMPLEMENTED AND LIVE-VERIFIED | `docker compose config --quiet` passed; frontend/backend/PostgreSQL healthy; localhost HTTP 200; API database health ok. Only backend/frontend were rebuilt. |
| Physical microphone and actual Gujarati/Hindi/Indian English spoken output | NOT TESTED | No real device interaction occurred. Mocked browser API tests are not microphone/audio evidence. |
| Current authenticated Payments screen vs every existing database row | NOT TESTED | Read-only aggregate SQL verified accounting state; current page was not exercised in an authenticated browser. |
| Four-size responsive browser acceptance and full voice-to-live-business-history workflow | NOT TESTED | Requires manual Windows Chrome/device acceptance on a dedicated test business. |

**Overall status: NOT READY for end-to-end voice acceptance.** Automation, isolated PostgreSQL persistence, Docker health, and API health pass, but no physical speech or full authenticated browser flow was performed. This checkout has no Git metadata, so a Git status/diff could not be reported. No existing data, schema, PostgreSQL volume, or transaction was altered by the audit.

### Manual acceptance still required

Use Windows Chrome at `http://localhost:8080` and a dedicated test business. At 390, 768, 1036, and 1440 CSS pixels, inspect all navigation, composer controls, draft fields, Inventory/Entities tabs, tables, and banners for overflow and keyboard/focus behavior. With actual microphone permission, record original transcript, selected recognition locale, parsed fields, read-back language/audio, corrections, confirmed API success, fresh History record, and dashboard values for the exact Hindi ₹1250 receipt, English Asha Store receipt, English North Supply purchase, and Gujarati receipt/sale/purchase/expense/supplier-payment phrases. If microphone or matching speech voice is unavailable, record that exact condition as NOT TESTED; do not use typed text as speech evidence.

