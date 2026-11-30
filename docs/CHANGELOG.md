# Documentation Changelog

## 2026-11-30 — Reliability, language metadata, and UI follow-up

- Preserved typed/recognized transcript language and locale across recognition-language changes; added distinct localized empty-capture, partial-capture, and unrecognized-command states with raw transcript display.
- Separated business recognition-language preference from transaction read-back-language preference (`recognition_language` / `speech_language`), changed spoken-language entry to supported-language selectors, and validate all language preferences against Gujarati, Hindi, and Indian English only.
- Reused the compact universal-entry component on Home and all other business screens. Added ORBIT styling, pressed states, visible labels, focus affordance, and responsive layout for entity tabs/search/forms/lists.
- Made operation banners mutually exclusive and cleared stale feedback on navigation.
- Verification: backend 122 passed / 1 opt-in PG skip; isolated PostgreSQL integration separately passed (1); frontend 60 passed / 11 files; production build passed; Compose config passed; all running services healthy; localhost HTTP 200 and API DB health ok.
- Read-only live DB audit: one business; 35000 paise expense; 200000 paise customer advance on a non-Asha customer; 125000 paise unallocated customer receipt associated with an Asha-named customer; no non-reversed SALE eligible for allocation. The supplied Payments screenshot dated 2026-11-28 is stale relative to the live 2026-11-30 database state.
- Docker Desktop was running despite an earlier sandbox named-pipe access error. Only frontend/backend were rebuilt; PostgreSQL container and named volume were preserved. Disposable isolated PostgreSQL test container was stopped/auto-removed after the test.
- Physical microphone, actual audible synthesis, authenticated browser flow, and responsive viewport checks remain NOT TESTED. Overall status remains NOT READY for voice acceptance.

## 2026-11-29 — Desktop and optional LAN test setup

- Default Compose frontend binding is loopback-only at 127.0.0.1:8080; backend and PostgreSQL remain un-published.
- Added docker-compose.lan.yml for an explicit single-IP private Wi-Fi preview while preserving localhost access.
- Added Windows Chrome and optional Android instructions, narrow Private-profile firewall guidance, and secure-origin microphone limitations.
- Increased mobile control minimums and added wrapping for long Indic read-back/source text. Physical Android and real speech testing were not performed.
- Verified the optional host binding against the current private Wi-Fi IPv4 and localhost (both HTTP 200), then restored the loopback-only default. Android itself was not tested.

> Current supported-language scope is Gujarati (gu-IN), Hindi (hi-IN), and Indian English (en-IN). Historical entries below record earlier implementation states; Marathi/Hinglish references are retired and are not current support claims.

## 2026-11-29 — Strategy and evidence baseline

- Added the central 15-document product, research, architecture, roadmap, measurement, business model, risk, and submission set plus index, assumptions, implementation status, and decision history.
- Recorded the user's approved choices: PostgreSQL for dev/prod, multilingual capability as a core requirement, two customer segments on a shared product, and owner-operated retail as the initial validation wedge.
- Reconciled older English-only/parser descriptions with current source evidence: deterministic phrase normalization tests cover constrained English, Hindi, Gujarati, Marathi, and Hinglish cases; the live microphone path is verified in English only; UI localization is incomplete; no Whisper model is present.
- Recorded PostgreSQL as configured/selected but not live-verified per the repository's dated acceptance report; SQLite remains test/import-only, not runtime.
- Marked unsupported market, product-market fit, superiority, price, and savings claims as unverified.

## 2026-11-29 — Verified prototype implementation pass

- Added versioned Alembic schema migrations for the existing SQLAlchemy schema and PostgreSQL append-only triggers. Unversioned schemas are compared before stamping; mismatches stop startup without guessing. Initial downgrade refuses to drop tables if any application table contains data.
- Removed the synthetic `demo-business` insert from fresh SQLite schema setup. Legacy backfill remains for old schemas. Updated regression/migration tests to require only actual business records.
- Made speech-language preference persistent per business from onboarding and Settings/composer selection; the selected language and recognition locale continue into the transcript extraction request.
- Updated Compose so `docker compose config` works without `.env`; local no-file mode uses private-network PostgreSQL trust auth, with SCRAM/password required for deployment. No external API key is read or required by the app.
- Verification: backend **97 passed, 1 skipped**; frontend **31 passed**; production build passed; Alembic upgrade/check/downgrade and populated-schema downgrade refusal passed on disposable SQLite; PostgreSQL offline SQL compiled; Compose config passed without `.env`. The PostgreSQL integration was skipped and Docker startup/browser E2E remain blocked/unverified in this environment.

## 2026-11-29 — Voice-first priority pass

- Added native-script language cards and sample controls for Gujarati, Hindi, Marathi and Indian English; removed Hinglish from primary selection.
- Improved selected-locale browser recognition, interim/final text, localized recovery copy, and no silent English fallback. Added matching-language speech synthesis selection without default-English substitution.
- Added localized spoken transaction summary, explicit confirm/cancel commands, and numeric amount correction on a pending itemless draft. Fixed mic-session text replacement so a correction does not reuse the prior recognized utterance.
- Verification: frontend **34 passed across 10 files**; production build passed; backend **97 passed, 1 skipped**. Gujarati correction/confirm test uses typed fixture and mocked APIs. A mocked output test verifies no English voice fallback. Headless Chrome rendered the onboarding screen at 390×844 and reported speech APIs present but zero voices; Windows audio-device enumeration returned none. Real microphone, audible output and background noise were not tested. PostgreSQL integration remains skipped. Sale plus partial payment in a single utterance remains unsupported.

## Existing historical documents retained

`MVP_SPEC.md`, `SUBMISSION_ACCEPTANCE_REPORT.md`, `PITCH_DECK_CONTENT.md`, `DEMO_PLAN.md`, and `ORBIT_COMPLETION_CHECKLIST.md` predate or mix snapshots from 2026-11-28 and 2026-11-29. Some statements in them are historical and conflict with later code or decisions. They have not been silently rewritten in this strategy pass. The present index, [decision log](14_PRODUCT_DECISION_LOG.md), and [implementation status](IMPLEMENTATION_STATUS.md) provide the current crosswalk. Update each source document during the next documentation maintenance pass, preserving dated historical findings.

## Source scope

The 2026-11-29 strategy snapshot above was documentation-only. The later voice-first pass changed frontend source/tests and the documents listed in that pass. No database schema, migration, dependency, or user data was changed by the voice-first pass.

## 2026-11-29 - Sale and receipt separation follow-up

- Fixed amount selection for sales with multiple figures: sale total is selected from sale context, while payment received requires an explicit receipt cue; absent or ambiguous receipt data is not inferred.
- A confirmed sale can atomically persist one explicit customer receipt and its allocation; retrying the same draft confirmation is idempotent. Balance assertions cover full, partial and no receipt.
- Added a complete sale review summary from the pending draft, pending-draft corrections, and automatic submission of final browser recognition text. Explicit confirmation remains a separate action.
- Verification: backend 108 passed, 1 skipped; frontend 36 passed across 11 files; production build passed. Live microphone, speech output, noisy-environment and PostgreSQL/Docker acceptance remain blocked/unverified in this environment. No schema migration or business data was changed.

## 2026-11-29 - Voice lifecycle, accessibility, and documentation pass

- Final recognition is now buffered through the browser recognition session and submitted once on session end; cancellation suppresses accidental empty retry behavior. A processing guard prevents concurrent transcript submissions.
- Added native-script composer action labels for Gujarati, Hindi and Marathi and localized cancel-listening and unavailable-voice feedback. A matching-language voice remains mandatory; visible state names the audio limitation.
- Updated README, requirements, architecture, multilingual strategy and testing docs with current parser/read-back evidence and explicit hardware/PostgreSQL blockers. Added an active implementation checklist to status.
- Verification: backend 108 passed, 1 skipped; frontend 44 passed across 11 files; production build passed. Physical microphone, speech output, PostgreSQL and Docker acceptance are not claimed.

- Added mocked language-safe synthesis tests for `gu-IN`, `hi-IN`, `mr-IN`, and `en-IN`; missing Hindi/Marathi voices do not substitute English. These tests are not audible-output verification.
- Final verification for this pass: backend 108 passed, 1 skipped; frontend 44 passed across 11 test files; production build passed; `docker compose config --quiet` passed. Docker startup, PostgreSQL integration, real microphone and real speech output remain unverified.

## 2026-11-29 - Hindi/Gujarati customer receipt matching

- Canonicalized Hindi customer-receipt expressions including the reported `आज ... से हमें ... रुपए मिले हैं`, and Gujarati receipt expressions using `પાસેથી` or customer-name `એ` forms.
- Added conservative Indic-script name transliteration for matching existing business customers to Latin-script records. Unique matches resolve; ambiguous matches expose selectable existing customers; unknown names remain proposed and are not created during interpretation.
- Kept receipt classification explicit and financially unchanged. Localized the classification question/options for Hindi and Gujarati and read the question aloud when a receipt draft still needs the user's choice.
- Verification: backend **115 passed, 1 skipped**; frontend **46 passed / 11 files**; production build passed. The isolated PostgreSQL integration test also passed against the Compose PostgreSQL service. No real microphone or audible speech test was run. No migration or existing business data change.
# 2026-11-29 — Multilingual reliability follow-up

- Retired Marathi and Hinglish from the active supported-language scope; current locales are gu-IN, hi-IN, and en-IN.
- Added regressions for 1,020 receipt cases in the three current language modes, Hindi recognition clutter/unknown counterparty handling, Gujarati ASR name misrecognition without fuzzy reassignment, and Hindi/Gujarati number words.
- Kept original transcripts and draft locale metadata separate from normalized parsing; invalidated stopped/changed recognition sessions to avoid late stale submissions.
- Receipt summaries use actual draft values, including proposed/unknown customer and receipt allocation state.
- Final verification: backend 115 passed / 1 opt-in PG test skipped (then separately passed on isolated PostgreSQL); frontend 51 passed; production build passed; clean Compose startup and health passed. Parser tests are fixture evidence only. Real Gujarati/Hindi microphone and spoken-output acceptance remain unverified.


## 2026-11-29 — Comprehensive transaction reliability audit

- Fixed amount-first Hindi receipt normalization for the exact ₹1,250 phrase and preserved the original transcript.
- Added typed unresolved counterparty data (spoken name, customer/supplier kind, match options); retained explicit proposed-entity review for unknown names.
- Kept frontend draft state when interpretation fails.
- Added authenticated, business-scoped active-draft listing and explicit UI resumption after reload; terminal drafts are omitted and switching is blocked while another draft is active.
- Added asynchronous voiceschanged discovery, language-tag matching, synthesis error handling and a visible spoken-guidance retry. Physical audio is NOT TESTED.
- Final verification: backend **122 passed, 1 skipped** (opt-in PostgreSQL test skipped because ORBIT_TEST_POSTGRES_URL was unavailable); frontend **56 passed across 11 files**; production build passed. Targeted exact Hindi/English ₹1,250 and receipt/purchase persist→history→dashboard checks passed. Compose configuration validation passed; Docker engine, local API health and physical audio were unavailable/not tested.
- No schema migration, database reset, volume deletion, or existing business-data mutation was performed. The checkout has no .git directory.

