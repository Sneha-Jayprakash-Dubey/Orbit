# 11 — Testing and Acceptance Criteria

This document defines evidence needed for claims and release gates. It does not assert that all gates pass. Existing test names and results are mapped in [implementation status](IMPLEMENTATION_STATUS.md).

## Current audit evidence (2026-11-30)

- Backend full suite: 122 passed, 1 opt-in PostgreSQL integration skipped because the ordinary run had no configured URL. The integration was then run separately against a disposable PostgreSQL 16 container with no volume: 1 passed. It verifies migration/schema setup, auth, receipt and expense persistence, idempotent retry, history/dashboard reads, rollback, and read-after-restart.
- Frontend: 60 passed across 11 files. Production TypeScript/Vite build passed.
- Compose validation passed. The existing backend, frontend, and PostgreSQL containers were healthy before update; only backend and frontend were rebuilt. After update all three were healthy. `http://localhost:8080` returned 200 and `/api/health` reported `{"status":"ok","database":"ok"}`. The existing PostgreSQL volume was preserved.
- Read-only accounting audit: the current single business has one expense totaling 35000 paise, two customer receipts totaling 325000 paise (200000 ADVANCE, 125000 UNALLOCATED), and no sale. The ₹1250 receipt is linked to an Asha-named customer; the ₹2000 advance belongs to another customer. No sale is eligible for allocation. The Payments image supplied in the repo is dated 2026-11-28 and predates the live database result.
- No authenticated live-browser comparison of every payments/history/dashboard row was performed. No responsive browser measurements at 390/768/1036/1440, physical microphone, or actual audio output were performed.

### Manual Windows Chrome acceptance

1. Confirm `docker compose ps` reports backend, frontend, and PostgreSQL healthy. Open `http://localhost:8080` and create/use a dedicated test business; do not run examples against the existing business data.
2. At 390px, 768px, 1036px, and 1440px, inspect Home, Transactions, Payments, Inventory, Entities, Settings, and History. Dashboard is not a separate screen. Check for horizontal overflow, tab wrapping, table usability, label visibility, focus indication, and overlapping alerts. Confirm the microphone is present only on Home.
3. Test typed parsing separately from microphone recognition. For live speech, record the actual transcript, selected locale, parsed intent and fields, written read-back, actual audio result, and any correction.
4. Run the Hindi exact utterance `रुपए 1250 आशा स्टोर से आज मिले`; expect CUSTOMER_RECEIPT, ₹1,250, current business date, Asha Store candidate, and explicit ADVANCE/UNALLOCATED choice. Also try `I received Rs 1250 from Asha store today.` and `I bought Rs 1250 from North supply today.` under en-IN.
5. Run all five English examples shown in the composer. Confirm each reviewed record only after checking amount, party, product/quantity when present, and date. Include partial payment only when its amount is explicit.
6. For Gujarati and Hindi, use the supported fixtures: sale `2 किलो Kaju Katli 1200 रुपये में बेचा` / `2 કિલો Kaju Katli 1200 રૂપિયામાં વેચ્યો`; purchase `North Supply से 2 किलो Kaju Katli 1200 रुपये में खरीदा` / `North Supply થી 2 કિલો Kaju Katli 1200 રૂપિયામાં ખરીદ્યું`; expense `डिलीवरी के लिए दो सौ रुपये खर्च किए` / `delivery માટે બે સો રૂપિયા ખર્ચ કર્યો`; receipt `Asha Stores से एक हजार रुपये मिले` / `Asha Stores થી એક હજાર રૂપિયા મળ્યા`; supplier payment `North Supply को पांच सौ रुपये दिए` / `North Supply ને પાંચ સો રૂપિયા ચૂકવ્યા`.
7. After confirmation, wait for backend-confirmed success, reload History and Dashboard, and compare the record/total. Retry a simulated failed save only after checking the draft remains; verify one record after retry. Cancel a draft and confirm totals do not change.
8. Record unavailable recognition/TTS as NOT TESTED for that device. Typed input and mocked speech tests are not evidence of microphone recognition or audible output.

## Quality dimensions

| Dimension | Metric definition | Collection method |
|---|---|---|
| First-day activation | Eligible new business records at least one correct, confirmed transaction on signup day / eligible new businesses. | Event timestamps and task audit; report assisted vs self-serve. |
| Time to first success | Time from onboarding start to first verified confirmed record. | Client/server timestamps; separately report assistance and retries. |
| Weekly active businesses | Unique business IDs with ≥1 meaningful confirmed transaction during a defined rolling/seven-day window. | DB events; exclude test/system events. Denominator eligible businesses. |
| Transactions per active business | Confirmed non-test transactions / active businesses over a stated period. | Database query and intent breakdown; avoid averaging inactive tenants into active-only metric. |
| Speech recognition error | Word error rate plus critical token error rate for amount/date/party/item/negation. | Consent-based labeled audio/transcript corpus; separate browser, language, device, noise. |
| Intent extraction accuracy | Correct intent and exact critical fields / adjudicated utterances. | Held-out labeled examples; separately score ambiguity detection and unsupported requests. |
| Correction rate | Drafts with at least one material user correction / reviewed drafts. | Versioned draft field changes; define material fields. |
| Duplicate transaction rate | Confirmed duplicate business events / confirmed events, adjudicated by defined dedupe policy. | Idempotency and participant review; retries are not automatically duplicates. |
| Failed transaction rate | Valid user-confirmed attempts failing before durable commit / valid confirmation attempts. | API/database outcomes and client state; distinguish user cancellation and validation. |
| D7/D30 retention | Cohort businesses completing a meaningful action 7/30 days after activation / activated cohort businesses eligible for observation. | Cohort query, calendar and inactivity definition published. |
| Time saved | Baseline task duration minus ORBIT total task duration, including review, correction, reconciliation and support. | Paired within-business observation; report distribution and sample, not just mean. |
| Willingness to pay | Actual paid conversion or scoped paid pilot; stated price preference reported separately. | Pricing interview plus real offer/transaction where ethical and feasible. |
| Referral rate | Activated businesses creating a qualified referred prospect / eligible activated businesses. | Referral source IDs; exclude incentive-only signups and report conversion separately. |

No baseline or target is known. Any future target must be labeled as a hypothesis with owner, date, cohort, and decision rule.

## Test pyramid and required suites

1. **Unit/domain:** money/quantity/date parsing, intent normalization, entity matching, idempotency, allocations, stock rules, permission predicates.
2. **Database integration (PostgreSQL required):** actual connection, Alembic upgrade/stamp, triggers, auth/session persistence, transaction confirmation, duplicate retry, rollback, dashboard aggregates, restart durability. Use a dedicated disposable DB; never point integration tests at user data. SQLite execution of the migration script is structural evidence only, not PostgreSQL evidence.
3. **API:** auth/CSRF/rate limits, membership, validation, tenant isolation, draft lifecycle, history/search filters, error contract.
4. **Frontend component:** registration, preferences, voice/text failure fallback, transcript fidelity, review/edit, confirmation status, history, entities, balances, keyboard/accessibility states.
5. **End-to-end browser:** register → business → transaction → review/edit → confirm → history/dashboard; run for staff and owner boundaries, retry/failure, target viewports 390, 768, 1036, desktop.
6. **Language evaluation:** held-out by language/dialect/speaker; ASR vs extraction vs UI scores; original-script preservation; noise/network/browser matrix; human adjudication.
7. **Operational:** backup/restore, migration from previous PG schema, logging redaction, health/readiness, startup failure, HTTPS/proxy, security review.

## Release gates

- No known duplicate or incorrect-amount path silently commits.
- PostgreSQL integration suite and migration upgrade gate pass on CI; no runtime SQLite fallback.
- Tenant isolation and role checks pass at API/database service boundaries.
- Every declared supported language meets documented end-to-end acceptance; otherwise label as limited/experimental and make status clear.
- Browser flows pass at 390, 768, 1036, and desktop without horizontal overflow or hidden confirmation/error state.
- Test and demo environments use synthetic/demo records clearly marked; no fabricated customer evidence.
- Production security, backups, data lifecycle, and privacy notices are reviewed before real financial reliance.

## Existing baseline, not current rerun

Baseline for this implementation turn: backend **95 passed, 1 failed, 1 skipped**; frontend **29/29 passed** after rerun outside the sandbox; frontend build initially failed in the sandbox before Vite loaded its config. The backend failure exposed fresh SQLite startup inserting an unowned legacy demo business. This was removed for current schemas, the migration-import expectation was corrected to reflect one real business row, and regression coverage was added.

Final post-change evidence: backend **97 passed, 1 skipped** (`backend/tests/test_schema_migrations.py` included); frontend **31 passed** across 9 files; `npm run build` passed. The skipped test is `test_postgresql_connectivity_migration_auth_and_transaction_flow` because `ORBIT_TEST_POSTGRES_URL` is unavailable. Alembic upgrade/check/downgrade was exercised on disposable SQLite, its initial revision compiles to PostgreSQL offline SQL, and a populated schema refuses downgrade without losing its row. `docker compose config --quiet` passes without `.env`; `docker compose up --build` and live PostgreSQL remain blocked because Docker Desktop's Linux engine pipe is unavailable. A headless Chrome process exited without a DevTools endpoint or DOM output, so no new browser E2E, viewport, or console result is claimed. Prior acceptance results are historical and cannot establish PostgreSQL readiness or multilingual live recognition.

## Voice-first pass evidence (2026-11-29)

- Frontend: **34 passed** across 10 test files. A Gujarati text fixture corrects the amount on a pending draft, checks the update API call, then checks explicit confirmation. Speech-service tests also verify that a mock English voice is not used for Gujarati. Browser recognition/TTS and APIs are mocked; this is not real-speech or database evidence.
- Production frontend build: **passed**. No backend files changed in this voice pass; prior backend **97 passed, 1 skipped** and live PostgreSQL remains blocked.
- Real microphone: not tested for Gujarati or Hindi in this pass; historical English evidence was not rerun. Browser locale capability was not verified on physical hardware.
- Real speech output: **not tested** on target hardware for any language. Voice selection checks only browser-reported installed voices.
- Headless Chrome: **onboarding screen rendered at 390×844** from the Vite app. Separate API probe reported SpeechRecognition and speechSynthesis interfaces present but no installed speech voices. Backend proxy logged `/api/auth/me` connection refused because the backend was not running; this is a UI smoke check, not a workflow/browser acceptance test.
- Windows audio-device enumeration returned no devices. Real microphone acceptance is blocked by unavailable input hardware in this environment.
- Noise, device-level network interruption, microphone denial, browser E2E and viewport checks: **not tested** in this pass.
- Partial payment in same sale utterance: **not implemented**, fails acceptance; parser uses the last detected amount as transaction amount.

## Critical sale/payment regression acceptance (2026-11-29)

Automated acceptance now distinguishes the sale total from an explicitly spoken customer receipt. Coverage includes full, partial and no payment, multiple/ambiguous amounts, a receipt cue with no amount, quantity clarification, Gujarati/Hindi phrase fixtures, confirmation persistence, outstanding balances and duplicate confirmation. Backend result: 108 passed, 1 skipped. Frontend: 44 passed across 11 files; production build passed.

The UI/spoken summary reads the pending draft fields from one shared object. Final Web Speech recognition text is submitted without a separate review-command tap. Confirmation still requires an explicit spoken confirmation in a new turn or the visible confirmation button. Silence does not commit. A failed backend confirm cannot produce the success message.

Unverified acceptance: actual Gujarati and Hindi microphone recognition, spoken output from installed locale voices, noisy-shop behavior, and real PostgreSQL integration. Current environment has no detected audio input devices, no voices in headless Chrome, no configured PostgreSQL integration URL, and an unavailable Docker engine. Automated parser fixtures are not live speech acceptance. Run the manual checks on a normal Chrome browser with a microphone and installed Gujarati/Hindi speech services, and run the PostgreSQL integration against a disposable PostgreSQL database before declaring the full workflow accepted.

## Current test evidence and blockers (2026-11-29)

Latest complete backend suite before this documentation update: 108 passed, 1 skipped. Final frontend suite after voice lifecycle, locale synthesis, and persistence-failure assertions: 44 passed across 11 test files. Final production build passed.

The backend test suite exercises deterministic Gujarati/Hindi phrase normalization, sale-versus-receipt classification, confirmation, payment allocation, balance and duplicate confirmation on the available SQLite test fixture. This is not PostgreSQL acceptance. The opt-in PostgreSQL integration test was skipped because `ORBIT_TEST_POSTGRES_URL` was not configured. `docker compose up --build` failed because the Docker engine named pipe was absent.

Frontend tests mock browser speech APIs or use jsdom. The new recognition lifecycle test verifies final transcript submission after `onend`; it is not a physical microphone test. This host exposed no audio input devices, and headless Chrome returned an empty synthesis voice list. Real speech, locale accuracy, voice playback, noisy environments, browser end-to-end persistence, and restart persistence remain unverified.

Before marking P0 voice acceptance passed, run the signature workflow on ordinary Chrome with a microphone and installed matching voices in Gujarati and Hindi, then run the backend Postgres integration and verify committed records after restart.

Compose configuration validation after this pass: `docker compose config --quiet` passed without `.env`. Container startup remains unverified because the Docker engine pipe is unavailable. Final frontend result: 44 passed across 11 files; `npm run build` passed. Backend result remains 108 passed, 1 skipped (no backend source changed after that run).

The frontend confirmation regression also forces the mocked confirmation endpoint to fail and asserts the draft remains visible, the localized failure is shown, and no success state is rendered. This validates the client-side failure behavior only; database rollback is covered by backend service/API tests, while live PostgreSQL rollback is not verified.

## 2026-11-29 - Hindi/Gujarati receipt regression evidence (earlier snapshot; superseded by current evidence below)

- Backend command: `python -m pytest tests -q -p no:cacheprovider --basetemp=../.pytest-tmp-final-voicefix --tb=short` from `backend/`.
- Result: **115 passed, 1 skipped**. The skipped test is the opt-in PostgreSQL integration test because the host test process has no `ORBIT_TEST_POSTGRES_URL`. Separately, that integration test passed against an isolated `orbit_voicefix_test` database in the running Compose PostgreSQL service.
- Frontend: `npm test -- --run` returned **46 passed across 11 files**; `npm run build` passed.
- Added backend regression cases cover the exact Hindi input, Hindi `से`/`ने` receipt order and `प्राप्त हुए`, Gujarati `પાસેથી` and attached `એ`, unique matching to an existing Latin-script customer, ambiguous/unknown parties, original transcript provenance, no write during interpretation, and classification remaining unresolved.
- Added frontend regression coverage verifies the Hindi/Gujarati allocation prompt and options, hides the internal field name, and keeps confirmation disabled until required details are supplied.
- The parser/API and frontend render tests are deterministic, not microphone or audible speech evidence. PostgreSQL evidence is from the dedicated isolated integration run described above; it is not a live microphone or deployed browser end-to-end test.
# Current voice-language scope and evidence (2026-11-29)

Official locales are Gujarati (gu-IN), Hindi (hi-IN), and Indian English (en-IN). Marathi and Hinglish are retired from current support; older references are historical only.

## Windows desktop and optional Android testing

- Desktop default: Compose binds frontend to 127.0.0.1:8080; test in Windows Chrome at http://localhost:8080. The API and PostgreSQL ports remain private to the Compose network.
- Optional Android: use docker-compose.lan.yml to add one host binding for the current Wi-Fi IPv4 while retaining localhost. Keep the phone and computer on the same private Wi-Fi; use the exact setup and firewall steps in README.md. Do not configure public exposure or router forwarding.
- The optional LAN page is HTTP without TLS; use only a dedicated test account and non-sensitive test records. Do not submit production credentials or real financial data over this preview.
- Microphone permissions and browser recognition are device/service dependent. Gujarati/Hindi synthesis needs a matching installed voice. LAN HTTP is not a secure origin, so Android microphone capture may be blocked; an Android page load is not voice acceptance.
- Automated component tests, production builds, and HTTP health checks are not physical desktop/phone tests. Record physical-device results separately. Android is optional and not a development or hackathon acceptance prerequisite.

Final verification on 2026-11-29: backend 115 passed and 1 opt-in PostgreSQL case skipped in the host suite; the PostgreSQL integration then passed separately against disposable orbit_voice_audit_test. Frontend 51 passed across 11 files and the production build passed. Fresh Compose startup with no .env and a new PostgreSQL volume succeeded; services were healthy, the main page returned HTTP 200, and API health reported the database as ok. Physical microphone and audible Gujarati/Hindi TTS remain untested.

Regression tests cover reported 1,020 receipt inputs in English, Hindi, and Gujarati; the noisy/cluttered Hindi prefix and Asansol candidate; Gujarati “Asha Chor” non-substitution; selected-language number words; source-transcript and locale metadata; dynamic receipt summaries; and stale recognition-session invalidation. These tests use text fixtures or component mocks. They do not prove live microphone recognition or audible output. See the results table in IMPLEMENTATION_STATUS.md and use a physical device/browser for live acceptance.



## Comprehensive reliability audit regressions (2026-11-29)

- Backend baseline: 115 passed, 1 opt-in PostgreSQL test skipped. Targeted new backend cases: 13 passed, including the exact Hindi receipt, English Asha Store receipt, North Supply purchase, 1,020 receipt regressions, ambiguous matches and all five intent workflows.
- Frontend baseline: 51 passed across 11 files. New tests cover unresolved counterparty rendering/read-back and asynchronous voiceschanged handling; current rerun results are in CHANGELOG.md.
- The five displayed English examples are verified through parser, draft confirmation, history and dashboard API tests. Responsive viewport automation is NOT TESTED.
- Saved-draft API tests verify active drafts can be fetched and terminal drafts disappear from the active list; the frontend test verifies explicit resumption. Business isolation follows the authenticated context in the API route and existing cross-business authorization coverage.
- PostgreSQL acceptance must use an isolated disposable database configured through ORBIT_TEST_POSTGRES_URL; never point it at the application database. If unavailable, mark PG persistence/read-after-write and Docker health NOT TESTED.
- Windows Chrome microphone and actual TTS steps are manual; typed commands and mocked speech APIs do not count as live voice evidence.



Manual acceptance steps for Windows Chrome are in README.md. Treat the complete task as NOT READY until the dedicated PostgreSQL transaction→fresh read→history→dashboard test and physical-device voice/read-back workflow have actual evidence. Automated parser fixtures, mocked TTS, component tests and a production build are not substitutes.

Final repository run: backend 122 passed / 1 skipped; frontend 56 passed / 11 files; production build and Compose configuration validation passed. PostgreSQL, live Docker/API health, responsive browser automation, microphone and actual speech output were NOT TESTED in this environment.

