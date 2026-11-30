# 02 — Market and Customer Research

## Research posture

This is a problem-framing baseline, not a total addressable market study. The repository contains no interview transcripts, pilot outcomes, market-size calculation, or willingness-to-pay evidence. External sources below describe broad digital and MSME context; none proves demand for ORBIT or a barrier in every shop.

## Segments and initial scope

- **A — Digitally underserved businesses:** owners whose working record may be paper, a register, calculator, memory, messaging, or basic apps. The exact mix must be observed.
- **B — Digitally dissatisfied businesses:** owners already using one or more business applications who can identify a costly workflow gap. “Dissatisfied” must be established in interview, not inferred from software use.
- **Initial validation:** owner-operated retail in India, per user decision. Choose a specific cohort, locality, and language mix before recruiting.

## Adoption barriers: evidence and product response

Evidence classes: **External context** is a cited broad finding; **Hypothesis** is unvalidated for ORBIT's target; **Unknown** has no useful direct evidence. Metrics are measurement proposals with no baseline or target.

| Barrier | Segment / evidence status | ORBIT response and needed capability | Validation and measure | Risk / limit |
|---|---|---|---|---|
| Habit and resistance to changing routines | A likely; B may resist another app. Hypothesis. | Let users record new events first; retain familiar routine; demonstrate one loop. | Observe first week; adoption by workflow, repeat confirmed entries. | Parallel books can increase duplicate effort. |
| Digital literacy | A potentially more exposed. External context: GSMA reports literacy/digital skills among mobile internet adoption barriers across surveyed markets; this is not a retail-software study. | Guided examples, clear controls, voice plus touch/text fallback, assisted setup. | Task completion without help; assistance minutes; error recovery. | Voice can exclude users with speech, hearing, or accessibility needs. |
| Language and communication | A and B vary by person/context. External context: GSMA discusses local-language content and literacy; no ORBIT demand proof. | Persistent preference, original-script transcript, language-aware extraction and recovery, localized UI. | Per-language end-to-end task success and correction rate. | Locale availability does not ensure dialect accuracy. |
| Time constraints | Both. Hypothesis; RBI payment survey is adjacent evidence only, not evidence for bookkeeping workflow time. | Fast first action; save only after concise review; avoid broad setup. | Median task duration versus current method, including corrections. | Faster entry can create downstream reconciliation work. |
| Trust and data accuracy | Both. Product hypothesis; financial consequence makes it critical. | Show exact transcript and fields, explicit confirmation, status, audit/correction path, duplicate protection. | Critical-field error rate; undo/correction rate; trust interviews. | Excessive confirmation can slow routine use. |
| Cost and unclear ROI | Both. No ORBIT price/ROI evidence. | Test transparent trial/entry tier and value explanation only after measured outcomes. | Price interviews, paid conversion, support cost, retention. | Free use does not prove sustainable willingness to pay. |
| Complicated interfaces | B reports may exist; target-specific evidence absent. RBI evidence concerns payment adoption, not business software UX. | Task-focused screen, progressive disclosure, contextual review. | Observed completion, navigation errors, time-on-task. | Simplifying can hide important controls. |
| Fragmented apps / repetitive entry | B hypothesis; no repository customer evidence. | Identify one cross-tool workflow; offer export/import only after reconciliation design. | Count handoffs and duplicate fields; minutes per complete workflow. | ORBIT itself can become another disconnected app. |
| Poor onboarding | Both hypothesis. | Minimal setup and first useful transaction; optional human assistance. | Onboarding drop-off, time to first confirmed record, help requests. | Assisted activation may not scale or predict self-serve retention. |
| Fear of losing records | A and B hypothesis. | Avoid forced bulk migration; preserve source; backup/export and import preview when built. | Migration concerns in interviews; import reconciliation error. | Never imply migration safety before end-to-end testing. |
| Limited support / awareness | Both. MSME Annual Report describes broad ecosystem needs including technology, digitalization, and skilling; not ORBIT channel evidence. | Shop demonstrations, local partners, clear help path. | Source-tagged activation, support response time, referral quality. | Partner reliance adds cost and privacy responsibilities. |
| Connectivity and device constraints | A may be more exposed; B varies. GSMA 2024 reports affordability, skills, relevance, safety, and access barriers in multi-country data including India. | Lightweight interface, resumable drafts, explicit connectivity errors; offline only if engineered/tested. | Failure by network/device; retry success; battery/data usage. | Current app has no verified offline speech or sync. |

## Research sources

1. Reserve Bank of India, *Annual Report 2022–23*, section “Awareness and Adoption of Digital Payments in India: Evidence from User Survey,” published 2023: [RBI publication](https://www.rbi.org.in/Scripts/PublicationsView.aspx?id=22459), accessed 2026-11-29. Merchant payment awareness/usage is adjacent evidence only; it does not measure business-record software adoption.
2. GSMA, *The State of Mobile Internet Connectivity 2024*, report published October 2024: [report PDF](https://www.gsma.com/somic/wp-content/uploads/2025/08/State_of_Mobile_Internet_Connectivity_2024.pdf), accessed 2026-11-29. Multi-country mobile internet research; use for broad accessibility context, not ORBIT market sizing.
3. Ministry of Micro, Small & Medium Enterprises, *Annual Report 2024–25*, [official PDF](https://www.msme.gov.in/sites/default/files/MSME-ANNUAL-REPORT-2024-25-ENGLISH.pdf), accessed 2026-11-29. National policy/program context, not direct evidence for these personas.
4. World Bank, *Digital Transformation of MSMEs* (2023), [official report PDF](https://documents1.worldbank.org/curated/en/099110723083021800/pdf/P17803602b993104209912039ee0f5a13d3.pdf), accessed 2026-11-29. Digital transformation constraints and complementary capabilities; global context does not validate ORBIT-specific demand.

## Next research sequence

1. Recruit a small, purposive mix of Segment A and B owner-operated retailers; report sample composition and limitations.
2. Observe a real sale, purchase/expense, and payment follow-up process without leading with a voice solution.
3. Map existing records, devices, language switching, staff roles, correction behavior, and authoritative source of truth.
4. Test a prototype against the current task; measure completion, field errors, time, help, and willingness to repeat.
5. Publish anonymized findings with date, method, consent, and disconfirming evidence. Do not generalize beyond the sample.
