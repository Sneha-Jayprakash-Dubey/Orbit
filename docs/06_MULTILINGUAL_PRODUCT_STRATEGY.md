# 06 — Multilingual Product Strategy

> **Current language scope (2026-11-29): Gujarati (gu-IN), Hindi (hi-IN), and Indian English (en-IN) only. Marathi and Hinglish were removed from active selection and API language validation. Historical material later in this document is superseded by this scope and must not be read as a current support claim.

## Product commitment

Multilingual capability is an **APPROVED core requirement**. A language can be advertised as supported only when the whole user journey is usable and tested. A browser locale selector or a few parser fixtures do not satisfy that bar.

## Capability layers

| Layer | Requirement | Current evidence / limit |
|---|---|---|
| Preference | Persist separate interface, recognition, and read-back choices. | Onboarding seeds `recognition_language` and `speech_language`; Settings edits them independently, and the composer changes recognition only. Both server-validated values are limited to en/hi/gu. Full interface localization is not implemented. |
| Recognition/input | Receive speech or text in the chosen language | Current browser locale choices are en-IN, hi-IN, and gu-IN; availability depends on browser/provider. Live microphone accuracy is unverified for Gujarati, Hindi, and Indian English. |
| Transcription | Preserve original text with the language configuration active when captured. | Original text is separate from editable text and retains the configured recognition language/locale across picker changes. Actual transcript-language detection is not claimed; no raw audio or Whisper pipeline. |
| Intent extraction | Extract intent, amount, date, party, item, quantity, and unit | Bounded parser fixtures cover English, Hindi, and Gujarati patterns; they do not establish open-ended accuracy or ASR quality. |
| Clarification | Ask concise questions in the user's chosen language; resolve ambiguity without guessing. | General draft clarification exists; complete language-aware UI/clarification is not evidenced. |
| Confirmation/errors | Render review, saved status, errors, and correction affordances consistently in language/script. | English interface; incomplete for other languages. |
| Search/report | Search original and normalized fields without corrupting script or tenant scope. | Search exists; multilingual UX/evaluation not verified. |

## Verified language claims as of 2026-11-29

- **English:** constrained parser tests; an English live microphone-to-draft/confirmation flow is recorded in `SUBMISSION_ACCEPTANCE_REPORT.md` dated 2026-11-28.
- **Hindi and Gujarati:** bounded normalization fixtures exist; live recognition, broad transaction extraction, localized full UI, and field validation are not verified.
- **Other languages:** no evidence reviewed. Do not list as supported.
- **Whisper:** no model files or Whisper dependency are present; ORBIT does not claim Whisper support.

## Implementation update (2026-11-29)

Speech-language selection now survives business reload/restart and is passed to the bounded intent normalizer. That is a preference/data-flow improvement, not evidence of native-speaker quality. Full localized onboarding/settings/clarification/confirmation/error copy remains incomplete. Hindi and Gujarati live speech were not tested in this implementation environment; no language beyond English has verified live-microphone evidence.

## Acceptance bar per language

For each locale/dialect, recruit representative speakers with consent and build a held-out set of realistic, varied transaction phrases. Score separately:

1. ASR transcript quality and critical-token accuracy (amount, negation, party, item, date).
2. Intent and field exact-match/partial-match rates, ambiguity detection, and unsupported-command behavior.
3. Original-script preservation and language/locale metadata correctness.
4. Clarification comprehension, correction success, and confirmation comprehension.
5. End-to-end task completion, critical financial errors, duplicates, and user corrections.
6. Browser/device/network availability and fallback task success.

Do not set numeric production targets until a baseline and error-cost review exist. Report sample size, dialect, noise, device, browser, and confidence limitations. Never tune and report on the same phrases only.

## Experience principles

- Let users select and change a persistent preference; never infer identity or business language from a single utterance alone.
- Retain recognized text in original script; show editable normalized fields separately.
- Explain the source and confidence of uncertainty in plain language; ask one material question at a time.
- Provide typed input and a clear retry path when speech is unavailable.
- Code-switching is outside current scope until separately evaluated.
- Localize permission, privacy, confirmation, error, empty, and recovery states—not only navigation labels.
- Make external speech processing and audio retention behavior clear before use.

Research context: GSMA's 2024 mobile connectivity research includes local-language relevance and literacy barriers, but is not evidence of ORBIT-specific language preference. See [market research](02_MARKET_AND_CUSTOMER_RESEARCH.md) and [open questions](ASSUMPTIONS_AND_OPEN_QUESTIONS.md).

## Prior voice-first implementation pass (superseded by the current implementation/evidence update below)

The current picker lists Gujarati (gu-IN), Hindi (hi-IN), and Indian English (en-IN). Browser Web Speech is the recognizer; no Whisper model or backend ASR provider is bundled. Availability and network processing are outside ORBIT control.

Browser speech synthesis chooses only a reported exact-language or same-language voice; it returns `unavailable` when none exists and never selects an English default for a Gujarati/Hindi request. Native-script onboarding choices can play a language sample, and the main composer can replay instructions. A spoken summary uses parsed intent, amount and available party name. Pending drafts support explicit localized confirm/cancel words and numeric amount correction for drafts without item lines. Corrections call the existing draft update API instead of creating another draft. Backend confirmation remains the persistence gate.

### Evidence and current limits

- **Gujarati:** an App test sends a Gujarati text fixture through amount correction and explicit confirmation against mocked APIs. No real Gujarati microphone or device voice test was performed. **Implemented, mock-tested; real speech unverified.**
- **Hindi:** locale/copy and control phrase path implemented; no complete Hindi correction test or real microphone/device voice test. **Partially implemented; unverified.**
- Marathi is outside current language scope.
- **Indian English:** locale/copy implemented; historical live microphone evidence is in `SUBMISSION_ACCEPTANCE_REPORT.md`, but was not rerun. **Historical evidence only; current correction loop not reverified.**
- Background-noise handling is not claimed. No confidence-aware provider or ORBIT-controlled denoising path was tested.
- Sale plus partial payment in one utterance is not modeled: the parser selects the last detected amount as the transaction amount. That workflow is **not implemented**.
- Browser speech voice lists and autoplay permissions were not inspected on physical target devices. Spoken output is **unverified per language**.
- Headless Chrome smoke check returned `SpeechRecognition: true`, `speechSynthesis: true`, and an empty `getVoices()` list. This proves API presence only; it proves no microphone capture or audible output. Windows audio-device enumeration returned no devices in this environment.

## Current implementation/evidence update (2026-11-29)

The composer has localized voice controls for the current language options. Recognition final results are guarded by session identity; read-back uses the pending draft and selected locale. TTS returns unavailable without a matching voice and does not substitute English for Gujarati or Hindi.

Sale extraction now separates total from a receipt only when receipt language is explicit. Full/partial/no receipt, multiple/ambiguous amounts, missing receipt amount, payment over total, and Gujarati/Hindi normalization fixtures have backend tests. An accepted pending-draft correction makes the user review and confirm the updated draft again.

Final automated evidence: backend 108 passed, 1 skipped; frontend 44 passed across 11 files; production build passed. No microphone/audio device is available here; headless Chrome exposes zero synthesis voices. Thus no real speech recognition or spoken output claim is made. Live PostgreSQL/Docker and noisy-shop behavior remain unverified.

Locale-safe synthesis unit coverage uses mocked browser voices and is code-path evidence only; no device emitted audio during testing.

## Reliability follow-up (2026-11-29)

- Interpretation preserves the source transcript, then applies bounded Gujarati/Hindi normalization and uses the selected locale metadata. Hindi receipt word orders, speech-clutter prefix, native digits, and number words are regression-tested; Gujarati uses bounded cue/number lexicons. These are text-parser tests, not recognition accuracy evidence.
- Customer resolution remains business-scoped. Exact normalized matches can resolve an existing customer; ambiguous candidates require selection; unknown or ASR-misrecognized names remain proposed and are never auto-created or fuzzy-assigned. For example, “Asha Chor” is not silently replaced with “Asha Stores.”
- Receipt read-back uses pending draft values and names, amount, date, and allocation state. An unknown field is expressed as needing confirmation; the app does not invent a customer or default receipt classification.
- Composer sessions are invalidated on stop and language changes to prevent late recognition callbacks from submitting an earlier transcript. The current draft retains source language/locale metadata.
- No live microphone or audible Gujarati/Hindi TTS test was possible here. Automated parser/component evidence is not real-device speech evidence.

### Observed failures and pipeline stage

| Observation | Stage implicated | Finding and action |
|---|---|---|
| Gujarati spoken numbers or “Asha Stores” arrive incorrectly recognized | Browser speech-to-text, then entity matching | ORBIT cannot repair audio it never receives. Preserve the browser transcript; bounded Gujarati number normalization handles recognized number words. A “Chor” candidate is not fuzzy-mapped to “Stores”; it remains proposed for user correction. Live ASR quality is NOT TESTED. |
| Hindi receipt phrase was shown without a party or complete fields | Normalization, intent/entity extraction | Previous patterns did not cover the reported filler prefix and receipt word order. Bounded Hindi receipt canonicalization now covers those forms, with tests for the exact 1,020 case and the Asansol clutter case. Asansol is retained as an unknown candidate rather than assumed to be a customer. |
| English “received 1020 from Asha store today” gave an incorrect/missing read-back | Shared entity matching and read-back | Receipt extraction/matching now exercises normalized existing-customer names. Read-back uses the actual draft customer and amount; 1,020 is asserted and a generic 1,000 template is rejected by tests. |
| Review showed prior source locale after changing language | Recognition lifecycle / UI state | A late callback could outlive a changed/stopped session. Session generation invalidation and clearing composer text now prevent stale callbacks and draft metadata is sourced from the submitting session. Component test covers late end after stop. |
| Technical allocation key surfaced to the owner | Review localization | The receipt summary uses plain-language allocation questions and does not render the internal key. The financial decision remains required before a receipt draft is ready. |

Latest verification: backend 115 passed, 1 opt-in test skipped in the host run; the skipped PostgreSQL test was then run separately against isolated PostgreSQL and passed. Frontend 51 passed; production build passed. Compose rebuilt and all services became healthy; frontend HTTP status was 200 and API health returned database=ok. Real device speech/TTS remains unverified.


## Audit update (2026-11-29)

The exact Hindi amount-first phrase रुपए 1250 आशा स्टोर से आज मिले now enters the customer-receipt path with ₹1,250 and current business date; original transcript and recognition locale remain separate. Ambiguous party names survive in the draft with choices. Speech output waits for asynchronously enumerated language voices and does not substitute another language. Actual Gujarati/Hindi recognition and audible output remain device-specific and NOT TESTED.

## Current language metadata and speech state (2026-11-30)

Interface language, configured recognition language/locale, preserved transcript source metadata, and transaction read-back language are separate values. Changing the recognition picker affects the next recognition session and does not clear or relabel the existing text. An empty recognition result, partial capture, and captured-but-unrecognized command have distinct recovery states. Browser voice discovery and fallback are automated only; actual Gujarati, Hindi, and Indian English sound output and physical recognition remain NOT TESTED. The app's general interface is still English, so this is not a claim of full UI translation.

