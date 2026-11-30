# 12 — Business Model and Unit Economics

No pricing, willingness-to-pay, market size, CAC, retention, revenue, gross margin, or support-cost evidence is present in the reviewed repository. This document specifies experiments and a model, not forecasts.

## Segment-specific value hypotheses

- **A — Digitally underserved:** willingness to pay may depend on immediate record retrieval, payment tracking, low setup effort, accessible language, and trust. A low-cost/free entry plus assisted onboarding is a hypothesis; support burden may dominate economics.
- **B — Digitally dissatisfied:** willingness to pay may depend on verified net time saved, fewer handoffs, and safe coexistence. Integration and reconciliation cost could erase savings. Existing software spend does not demonstrate demand for ORBIT.

## Packaging experiments

| Option | Hypothesis | What to learn |
|---|---|---|
| Free entry tier | Reduces trial friction for Segment A and discovery for B. | Activation, repeat use, abuse/support, conversion; define record export and limits transparently. |
| Time-limited trial | Helps users experience repeated value before paying. | Time to value, trial duration, renewal fairness, retention after trial. |
| Subscription per business | Understandable for owner-led shops. | Price comprehension, paid conversion, support/infrastructure cost. |
| Staff/workflow tier | May align cost with multi-user or advanced operations. | Need, role complexity, perceived fairness. |
| Assisted onboarding / partner service | Could improve setup and trust. | Labor cost, conversion, retention, partner economics and privacy boundaries. |
| Paid pilot | Evidence of operational value for B and supported A cohorts. | Actual purchase decision, success criteria, reversibility, support effort. |

Do not publish numeric price points as established. Test actual offers and report sample/selection bias; interview preference is weaker than a paid decision.

## Unit model to instrument

For each segment/cohort and channel, collect:

- Revenue per paid business and paid retention duration.
- Hosting/database/monitoring cost per active business and per transaction.
- Human onboarding and support minutes, cost, and escalation reason.
- Speech provider cost and data charges if any are introduced.
- Payment fees, taxes, refunds, credits, and bad debt if applicable.
- Acquisition spend/time per qualified activated business by channel.
- Integration onboarding, maintenance, and reconciliation support cost for B.

Contribution margin per cohort = collected recurring revenue − variable infrastructure/provider/support/payment costs. CAC payback and lifetime value require stable observed cohorts and should not be projected before that evidence exists.

## Decision criteria

Continue a packaging test only when users can explain the value, use the workflow repeatedly, and safely export/leave. Stop or redesign if operational errors or support/reconciliation cost exceed demonstrated value. See [GTM](08_GO_TO_MARKET_STRATEGY.md) and [measurement](11_TESTING_AND_ACCEPTANCE_CRITERIA.md).
