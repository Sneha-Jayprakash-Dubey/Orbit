# Assumptions and Open Questions

Status labels: **APPROVED** is a user decision; **HYPOTHESIS** needs evidence; **OPEN** needs a decision or technical check; **PROPOSED** is a recommendation.

## Product and customer

| ID | Question / assumption | Status | Validation or owner |
|---|---|---|---|
| A-01 | Owner-operated retail is the first validation wedge; specific shop type and geography are not selected. | APPROVED / OPEN | Choose a reachable cohort before recruiting. |
| A-02 | Digitally underserved and digitally dissatisfied owners have distinct triggers and barriers, while sharing a ledger foundation. | APPROVED strategy; HYPOTHESIS in-market | Interview and observe each segment separately; compare activation and retention. |
| A-03 | Voice can reduce entry effort for a subset of transactions without lowering correctness. | HYPOTHESIS | Time observed tasks against current workflow; include correction/error costs. |
| A-04 | Minimal setup and recording new activity without full history migration reduce adoption friction for Segment A. | HYPOTHESIS | Test first-session onboarding variants; track first confirmed record and abandonment. |
| A-05 | Segment B will accept ORBIT alongside current software if a narrow workflow is faster and records can be reconciled. | HYPOTHESIS | Workflow inventory, shadow mode, duplicate-entry and reconciliation study. |
| A-06 | Pricing, free tier, willingness to pay, channel economics, retention, and savings are unknown. | OPEN | Do not publish numeric claims; conduct paid pilot/pricing interviews. |
| A-07 | No customer interviews, pilot results, testimonials, or product-market fit evidence are present in the reviewed repository. | VERIFIED in reviewed docs | Add dated, consented research records when collected. |

## Product and language

| ID | Question / assumption | Status | Validation or owner |
|---|---|---|---|
| A-08 | A supported-language promise requires recognition, extraction, clarification, confirmation, errors, and useful UI text to work together. | APPROVED requirement | Define language-by-language acceptance in [multilingual strategy](06_MULTILINGUAL_PRODUCT_STRATEGY.md). |
| A-09 | Browser speech recognition availability and processing behavior differ by browser/provider. | VERIFIED constraint | Test supported browser/locale combinations; disclose audio routing and fallback. |
| A-10 | No bundled Whisper model or raw-audio backend pipeline exists in this repo. | VERIFIED repository inspection | Reassess only if architecture changes; never imply Whisper support. |
| A-11 | INR is the initial currency context; currency expansion is not committed. | PROPOSED | Confirm target businesses and accounting expectations. |
| A-12 | Staff permissions and single-owner workflows need field validation for actual shop teams. | OPEN | Test with owner/staff pairs and role-specific scenarios. |

## Technical and operational

| ID | Question / assumption | Status | Validation or owner |
|---|---|---|---|
| A-13 | PostgreSQL is the selected development and production database. | APPROVED | Do not revert to runtime SQLite. |
| A-14 | Current dev/prod PostgreSQL connectivity, schema initialization, auth persistence, and financial transaction flow have not been live-verified in the environment recorded by the acceptance report. | OPEN / BLOCKED by service availability at that time | Run dedicated PG integration test against disposable database; retain result and server version. |
| A-15 | SQLAlchemy `create_all` plus PostgreSQL trigger installation is current startup behavior; no Alembic versioned migrations are in the repo. | VERIFIED | Introduce reviewed, reversible/data-preserving migrations before schema evolution in production. |
| A-16 | SQLite remains acceptable for isolated fast tests and one-time legacy import only. | APPROVED architecture | Add PG CI coverage before launch. |
| A-17 | Production HTTPS/reverse proxy, backup/restore, retention, incident response, and independent security review are not evidenced. | OPEN | Set deployment environment and runbooks before real financial use. |
| A-18 | No external integrations are implemented or verified. | VERIFIED in reviewed repository | Start with explicit export/import formats and reconciliation design; verify vendor APIs and terms before claiming support. |

## Research questions

- Which retail workflows occur daily and have a clear existing source of truth?
- Which language and dialect do owners actually use for each transaction, and how often do they switch mid-sentence?
- Who else enters, corrects, or reviews transactions? What approval boundaries are expected?
- What error rate is financially tolerable, and which amounts or intents need stronger confirmation?
- Does a paper register remain the authoritative fallback during a pilot?
- Which current application, if any, is the authoritative system for a digitally dissatisfied business?
- What consent, retention, export, and deletion behavior do customers expect for audio, transcript, financial records, and account data?
