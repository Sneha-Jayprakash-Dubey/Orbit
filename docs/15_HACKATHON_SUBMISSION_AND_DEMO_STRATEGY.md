# 15 — Hackathon Submission and Demo Strategy

## Honest story

ORBIT explores a voice-assisted operating layer for small-business records. The initial validation target is owner-operated retail across two adoption contexts. Demonstrate the current working loop and clearly distinguish tested code, limited language fixtures, and unverified infrastructure from the long-term vision.

## Recommended demo flow

1. Show registration/business setup using a disposable demo environment.
2. Choose the available input language; for the proven live speech path, use English. If showing Hindi/Gujarati/Marathi/Hinglish, label it as bounded parser test coverage unless that exact live browser flow has first been reverified.
3. Enter or speak one representative transaction; show the original transcript and separate extracted draft.
4. Explain ambiguity; edit a field; show that prior review is invalidated where applicable.
5. Confirm explicitly and show saved status, history, and database-derived dashboard. Retry behavior should not duplicate the record.
6. Show a second intent only if rehearsed against the same known environment; avoid using real customer data.

## Claims and disclosures

- PostgreSQL is configured as the intended dev/prod runtime, but the recorded acceptance report did not verify a live PostgreSQL instance. Do not claim PG acceptance until the integration test is run successfully.
- Parser tests cover constrained phrases in five language variants; the recorded live microphone verification is English only. Do not imply Whisper: no model or Whisper dependency is in the repository.
- UI is currently English; multilingual UI is a requirement, not a completed feature.
- No verified third-party integrations, offline recognition, production compliance certification, PMF, market leadership, customer testimonials, pricing validation, or measured savings are evidenced.
- Existing reports show prior backend/frontend test/build results, but they are historical; identify dates and rerun before submission claims.

## Demo readiness checklist

- Use isolated data and a dedicated demo account; verify no customer information is visible.
- Verify PostgreSQL connectivity, migration state, and clean restart before a PostgreSQL-backed claim.
- Seed only clearly labeled synthetic demo records; never present them as customer data or research evidence.
- Rehearse network denial, microphone permission denial, recognition failure, duplicate retry, and database failure messages.
- Test at 390, 768, 1036, and desktop; check browser console and keyboard focus.
- Prepare a typed fallback so speech-provider availability does not block the core demonstration.
- State the current limitation and next experiment as part of the demo, not as a hidden footnote.

## Submission narrative structure

Problem context with cited limits → two segment hypotheses → observed user workflow (only if actually researched) → current product flow → architecture/data integrity → measured results (only if run) → gaps and roadmap → specific next validation. See [implementation status](IMPLEMENTATION_STATUS.md), [research](02_MARKET_AND_CUSTOMER_RESEARCH.md), and [testing](11_TESTING_AND_ACCEPTANCE_CRITERIA.md).
