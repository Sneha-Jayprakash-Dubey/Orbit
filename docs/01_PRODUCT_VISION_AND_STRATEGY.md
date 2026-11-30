# 01 — Product Vision and Strategy

## Vision

**Brand positioning:** “One mic. Your entire business.”

Make everyday business operations accessible through natural, multilingual voice interaction that produces reliable, structured, searchable business records. The ambition spans small businesses across industries; the near-term strategy is deliberately narrower: validate owner-operated retail workflows in India.

## Strategic choices

| Choice | Status | Why / constraint |
|---|---|---|
| Serve digitally underserved and digitally dissatisfied businesses | APPROVED by user | Their adoption contexts differ; one ledger and transaction foundation should serve both. Validate their jobs and journeys separately. |
| Begin validation with owner-operated retail | APPROVED by user | Keeps workflows and acceptance testable; no claim that all retail shops share one workflow. |
| PostgreSQL for development and production | APPROVED by user | Persistent relational records and transaction guarantees are central. Actual service integration still needs proof. |
| Multilingual capability is a core requirement | APPROVED by user | Treat a language as supported only after end-to-end recognition/input, extraction, recovery, confirmation, and UI acceptance. |
| Require explicit review and confirmation before financial write | APPROVED product principle | Protects against uncertain speech/intent and makes user control observable. |
| Complement existing tools until proven replacement value | APPROVED strategic direction | Especially relevant to Segment B; no integration compatibility is currently established. |

## Customer problem framing

Some owners may rely on paper, memory, calculators, messaging apps, or informal ledgers. Others already use software but may experience repeated entry or fragmented workflows. These are segments to investigate, not universal facts. ORBIT's testable proposition is: for a narrow set of recurring business events, an owner can speak or type a short command, inspect the extracted fields, correct uncertainties, confirm once, and retrieve a dependable record later with less effort than their current method.

## Product thesis and guardrails

1. **Correct records before broad automation.** Incorrect amount, party, intent, or duplicate is more costly than a slower flow.
2. **Voice is an input mode.** It is not differentiation by itself; the quality of structured understanding and the resulting record matter.
3. **Language is a system capability.** A locale selector without reliable downstream handling is not multilingual support.
4. **Trust is visible.** Show transcript, extracted fields, unresolved choices, saved status, and correction path.
5. **Coexistence comes before migration.** Do not ask Segment A to import years of history or Segment B to abandon a working system without evidence.
6. **No unsupported claims.** Repository tests are not customer validation; parser phrase coverage is not speech accuracy; app controls are not production security certification.

## Outcomes to learn

- Can a first-time owner complete a useful, correct, confirmed transaction without assistance?
- Which transaction types and languages form the smallest useful daily loop?
- Does a searchable confirmed record build trust and repeat use?
- For existing-software users, is one workflow measurably quicker after accounting for review and reconciliation?
- Are error costs, support needs, and willingness to pay compatible with a sustainable service?

Definitions and measurement methods are in [requirements](04_PRODUCT_REQUIREMENTS_DOCUMENT.md) and [testing](11_TESTING_AND_ACCEPTANCE_CRITERIA.md). See [market evidence limits](02_MARKET_AND_CUSTOMER_RESEARCH.md) and [assumptions](ASSUMPTIONS_AND_OPEN_QUESTIONS.md).

## Strategic non-goals for initial validation

- A universal system for every small-business vertical.
- Automatic posting without user confirmation.
- Replacing accounting or billing products before validated workflow fit.
- Claiming market leadership, unique technology, product-market fit, universal language support, offline recognition, or guaranteed savings.
- General conversational access to business data until query correctness and authorization are tested.
