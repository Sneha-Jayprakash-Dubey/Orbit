# ORBIT Documentation

**Documentation baseline:** 2026-11-29. This index is the canonical entry point for product strategy, requirements, architecture, delivery status, and evidence. The documents describe a focused validation product for owner-operated retail; broader small-business coverage is a long-term vision, not a validated market claim.

## Start here

1. [Product vision and strategy](01_PRODUCT_VISION_AND_STRATEGY.md)
2. [Market and customer research](02_MARKET_AND_CUSTOMER_RESEARCH.md)
3. [Personas and problem validation](03_CUSTOMER_PERSONAS_AND_PROBLEM_VALIDATION.md)
4. [Product requirements](04_PRODUCT_REQUIREMENTS_DOCUMENT.md)
5. [Technical architecture](05_TECHNICAL_ARCHITECTURE.md)
6. [Multilingual product strategy](06_MULTILINGUAL_PRODUCT_STRATEGY.md)
7. [Onboarding and adoption](07_ONBOARDING_AND_ADOPTION_STRATEGY.md)
8. [Go to market](08_GO_TO_MARKET_STRATEGY.md)
9. [Roadmap and prioritization](09_PRODUCT_ROADMAP_AND_PRIORITIZATION.md)
10. [Competitors and differentiation](10_COMPETITOR_ANALYSIS_AND_DIFFERENTIATION.md)
11. [Testing and acceptance](11_TESTING_AND_ACCEPTANCE_CRITERIA.md)
12. [Business model and unit economics](12_BUSINESS_MODEL_AND_UNIT_ECONOMICS.md)
13. [Risk, privacy, security, and compliance](13_RISK_PRIVACY_SECURITY_AND_COMPLIANCE.md)
14. [Decision log](14_PRODUCT_DECISION_LOG.md)
15. [Hackathon submission and demo](15_HACKATHON_SUBMISSION_AND_DEMO_STRATEGY.md)

## Operating documents

- [Assumptions and open questions](ASSUMPTIONS_AND_OPEN_QUESTIONS.md) — items requiring research or an explicit decision.
- [Implementation status](IMPLEMENTATION_STATUS.md) — code-backed snapshot, known gaps, and evidence references.
- [Changelog](CHANGELOG.md) — dated changes and reconciliation of older claims.
- [MVP specification](MVP_SPEC.md), [completion checklist](ORBIT_COMPLETION_CHECKLIST.md), [submission acceptance report](SUBMISSION_ACCEPTANCE_REPORT.md), [demo plan](DEMO_PLAN.md), and [pitch content](PITCH_DECK_CONTENT.md) are retained. Read this index and implementation status first; older documents include dated claims that have since changed.

## Evidence labels

**Verified in repository** means source or tests show the behavior. **Externally supported** means the cited source supports a general context claim, not ORBIT demand or customer outcomes. **Hypothesis** needs customer validation. **Approved** records a decision explicitly given by the user. **Proposed** is a recommendation, not authorization to claim implementation. Metrics have no baseline or target unless clearly marked as a test hypothesis.

## Current strategic decisions

- **APPROVED:** Initial validation focuses on owner-operated retail and serves both digitally underserved and digitally dissatisfied businesses through one product foundation and distinct adoption journeys.
- **APPROVED:** PostgreSQL is the selected database for development and production. Actual PostgreSQL connectivity and integration behavior remain unverified in the recorded environment.
- **APPROVED:** Multilingual capability is a core product requirement. Current implementation evidence is limited; it is not a claim of completed localization or robust multilingual speech recognition.
- **APPROVED:** Voice is an interaction direction, not a standalone differentiation claim. Explicit review and confirmation protect the financial record.

See [decision log](14_PRODUCT_DECISION_LOG.md) for history and impacts.
