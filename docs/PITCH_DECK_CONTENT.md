# ORBIT — Hackathon pitch deck source

**Positioning:** Run your business by speaking. Understand your business by asking.

This is a prototype status deck. It contains no customer, revenue, pricing, partnership or product-market-fit claims. Market numbers are contextual proxies, not ORBIT revenue or a validated serviceable market.

## 1. The daily record-keeping problem

Small owner-operated businesses handle sales, purchases, expenses and payments throughout the day. Recording the details later creates friction and stale books. This is ORBIT's product hypothesis; customer discovery has not yet validated its scale.

## 2. First user

An owner-operated Indian shop or small service business that wants to keep a simple daily record without learning a full accounting package. The initial prototype focuses on a single business and owner/staff roles.

## 3. The product

ORBIT combines two jobs: capture a business event through a reviewed voice or typed draft, then ask bounded questions about saved records and balances.

## 4. Voice-first workflow

Speak or type → deterministic intent and field parsing → clarify missing information → review/edit draft → explicitly confirm → commit → inspect History and balances. The browser speech provider is external to ORBIT and device dependent. Automated parser fixtures are not live microphone evidence.

## 5. Financial safety

Values are integer paise. Receipts and supplier payments are separate from sales and purchases. Allocations link payment events to bills. Corrections create replacements and keep originals in audit history; reversals are explicit and excluded from active totals. Backend balances are authoritative.

## 6. Business Assistant

Authenticated, read-only phrase routing queries the active business's persisted records. It can report supported period totals and open customer/supplier balances with dates, methodology and records. Unsupported questions request clarification. It is deterministic, not a general conversational model. Expenses have no paid/unpaid status, so unpaid expense totals are unavailable.

## 7. Why ORBIT

The prototype joins a review-before-save voice entry path with explicit payment allocation and business-scoped balance queries. Differentiation is a product hypothesis; no competitor research, customer comparison or usage evidence is claimed here.

## 8. Addressable market — context, not a forecast

MoSPI's ASUSE 2023–24 estimates 7.34 crore establishments in India's unincorporated non-agricultural sector; its broad “trade” category accounts for about 2.28 crore. This is a census-style sector proxy, not ORBIT's addressable market: it includes businesses that may not need or be able to use this product. A 0.1% adoption scenario across that trade proxy would be 22,807 businesses; 1% would be 2,28,069. These are arithmetic scenarios only, not forecasts or traction. Pricing is untested, so no revenue TAM is presented. Source: [MoSPI ASUSE 2023–24, Statement 2](https://mospi.gov.in/sites/default/files/publication_reports/ASUSE_2023_24_Full_Report-L.pdf), fieldwork October 2023–September 2024.

## 9. Go to market — hypothesis

Start with a small, observed pilot among independent retailers in one language/region; measure setup completion, weekly active recording, correction rate, record accuracy and retention. Test assisted onboarding through local business communities only after permission and partner validation. No channel or partner is currently secured.

## 10. Technology and dependencies

React/TypeScript, FastAPI, SQLAlchemy, PostgreSQL, Alembic and Docker Compose. Web Speech API recognition/synthesis availability is controlled by browser/device/provider. No paid LLM API key is required. PostgreSQL is the runtime database; tests use isolated SQLite databases unless the opt-in PostgreSQL integration test points to a disposable database.

## 11. Risks and fallback

- Browser speech recognition may be missing, unavailable offline, inaccurate in a noisy shop or unsupported for a locale. Fallback: type the transcript, review every field and save only after explicit confirmation.
- Hindi/Gujarati recognition and TTS vary by device. Do not claim live support without device-specific evidence.
- The prototype's UI is mostly English; some assistant and voice labels are localized.
- This is not production security certified. Before deployment: HTTPS, managed secrets, hardened database authentication, independent security review and recovery testing.
- Model gaps: expense payment status, profit, tax, bank reconciliation and arbitrary natural-language questions are out of scope.

## 12. Roadmap and prototype status

**Implemented and automated-tested:** five transaction intents, reviewed drafts, authenticated business scoping, integer-paise balances, payment allocations, correction/reversal proposals, audit trail and bounded assistant totals/open balances.

**Next:** real device voice acceptance in English/Hindi/Gujarati; end-to-end mobile viewport checks; expense settlement model; full interface localization; broader assistant query tests; customer discovery and willingness-to-pay tests.

**Current evidence (2026-11-30):** Backend full suite: 135 passed, 1 skipped. Frontend full suite: 67 passed. Production build passed. A uniquely named Compose stack on localhost:18084 reached healthy frontend/backend/PostgreSQL; an isolated browser registration, typed expense save, and Business Assistant query returned the persisted amount and supporting record. Exact Gujarati, Hindi and Indian English parser examples are covered by automated tests. Physical microphone capture and language-specific live speech remain unverified; no GitHub publication, YouTube upload or public deployment occurred.

## 13. Ask

Help ORBIT observe a small, consented pilot with real owner-operated businesses and the devices/languages they already use. The immediate goal is evidence about capture accuracy, correction frequency and sustained daily use — not a claimed rollout.
