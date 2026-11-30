# ORBIT Complete User Manual

This guide describes the current code in this repository. ORBIT is a prototype record-keeping app; it is not a bank, tax filing service, or full accounting package.

## What ORBIT does

ORBIT helps an owner-operated shop record sales, purchases, expenses, customer receipts, and supplier payments. The owner can type or speak a short command, check the proposed details, correct them, and explicitly confirm. Confirmed records are stored under the signed-in business. The dashboard, history, payment allocation tools, and Business Assistant read those saved records.

The main difference from a conventional bookkeeping form is the shared voice/typed entry point and review-before-save step. The voice path uses the browser's speech-recognition service. ORBIT's backend then applies bounded phrase and number rules; it is not a general language model and cannot reliably understand arbitrary conversation.

## Start and sign in

For local Docker use, see the README. The normal Compose URL is `http://localhost:8080`; an operator may choose another `HOST_PORT`. The first screen offers registration or login. Registration creates the user and business together. Use a dedicated fictional demo business for presentations. Login returns to the business associated with the authenticated user. Sign out is in the top-right header.

The backend stores passwords as hashes and uses an authenticated session. Do not use production credentials in a recording. The project has no administrator-provided demo login in the code; create a test account instead.

## First setup and language

After registration, the app opens Home. Open **Settings** in the top navigation to edit business name/type and choose:

- **Interface language**: display preference (English, Hindi, Gujarati). Many application pages and labels remain English; selection does not translate every screen.
- **Recognition language**: language sent to browser speech recognition (Indian English `en-IN`, Hindi `hi-IN`, or Gujarati `gu-IN`).
- **Read-back language**: voice used for transaction read-back where a matching system voice is available.
- **Spoken languages**: a saved preference list. It does not make a browser recognizer support every language.

These preferences are independent. The Business Assistant microphone uses the recognition-language preference; its visible button follows the display language.

## Record a transaction

1. Open **Home** or **Transactions**. Both show the universal entry composer.
2. Choose the spoken language in the composer if it is shown, then press its microphone button; or type in the command box.
3. Wait for recognition to stop and inspect the original transcript. The browser may need network access and microphone permission.
4. ORBIT classifies the phrase and extracts only fields covered by its parser. A missing or ambiguous party, product, amount, date, payment status, or receipt classification may require an answer or manual correction.
5. Review the draft. Check transaction type, party, amount, date, product/quantity and whether the customer paid or supplier was paid. Review does not itself save a financial record.
6. Press the explicit confirm/save control once. A success response appears only after the API confirms persistence. If save fails, correct/retry from the retained draft.

Sales and purchases affect stock only when linked item quantities are explicitly present. Sale stock checks can prevent confirming a quantity greater than recorded stock. An unpriced product can be proposed with its spoken total, but ORBIT does not invent a per-unit price.

A simple phrase such as `purchase of Rs 150 for milk` is kept as a ₹150 purchase with `milk` in its description. It does not identify a supplier, quantity, or inventory item. Select the supplier and review whether the purchase was paid before confirming. The record has no stock movement unless you provide a product-linked quantity.

## Corrections, allocations, cancellations

Use **History** for confirmed records and audit events. The correction/reversal buttons open an action proposal. Review the reason, affected record versions, and replacement where applicable, then complete the action's confirmation/approval steps. A reversal preserves the original as history and excludes it from active totals. It is not a delete button.

In **Payments**, open **Allocations** to propose linking a customer receipt to a sale or a supplier payment to a purchase, or to release an allocation. The payment and its allocation are separate records. An unallocated customer receipt or supplier payment must be explicitly classified as **ADVANCE** or **UNALLOCATED**. These labels are not interchangeable. A supplier payment classified as **ADVANCE** appears in the dashboard's supplier-advances total, but this path has less backend regression coverage than customer advances; verify it carefully before relying on it.

To abandon an unconfirmed draft, use its **Cancel** control. This marks the draft cancelled; it does not cancel a confirmed sale/payment. For confirmed records use the approved reversal workflow.

## Find saved information

- **Home**: summary cards and recent activity. Sales/purchases/expenses are gross recorded activity; customer receivables and supplier payables are balances, not revenue or profit.
- **Transactions**: filtered register for transaction types, parties, status, dates, and amount ranges, with pagination.
- **Payments**: receipts and supplier payments, allocation amount, remaining amount, classification, allocation panel, and reversal proposal.
- **History**: confirmed transaction/payment history plus append-only audit events; search/filter and correction/reversal actions live in the history component.
- **Inventory**: product quantities derived from explicit purchase/sale stock movements. A zero or shown quantity is not a physical stock count.
- **Entities**: manually manage customers, suppliers, products, services, categories, units, and stores. The entity screen does not have voice actions.
- **Settings**: business details and independent language preferences.
- **Business Assistant**: bounded read-only questions over the current business's saved rows. It displays a date range and supporting records for supported queries.

There is no separate Reports page, profit report, or customer/supplier statement screen in the current navigation. Home summaries and supported Business Assistant answers are the available summaries.

## Business Assistant

Open **Business Assistant**, choose one of its suggested questions or type your own, and press **Ask ORBIT**. The small microphone button can place a recognized question into the text box; it does not submit automatically. The backend uses authenticated, business-scoped queries and a fixed phrase router. It never runs user-provided SQL. See [the Business Assistant guide](ORBIT_BUSINESS_ASSISTANT_GUIDE.md) for exact patterns and limits.

## If something goes wrong

- **Microphone button does nothing / permission error**: allow microphone access for the local secure context, check the selected recognition language, retry, or type the command. A browser without Web Speech recognition cannot use the microphone.
- **Wrong words**: edit the transcript/question before asking ORBIT; do not confirm a transaction until every field is correct.
- **Clarification required**: answer the missing field or change the phrasing to one of the tested examples. Do not assume the parser guessed correctly.
- **Unknown customer/supplier/product**: add it in Entities or review the explicit proposed entity on the draft. Confirm only if it is the right record.
- **Transaction not in totals**: check its type, business date, reversal status, and whether it is a payment (payments are not gross sales/purchases). Check payment allocation separately.
- **Business Assistant says clarification**: the wording is outside its bounded patterns or the data needed for that calculation is not stored. Try a supported question rather than treating clarification as zero.
- **App/API unavailable**: check `docker compose ps`, then `http://localhost:8080/api/health` (substitute the configured port). Do not run `docker compose down -v`; that deletes the database volume.

## Evidence and limits

Verification run for this submission preparation (2026-11-30):

- `python -m pytest -q -p no:cacheprovider --tb=short --basetemp .pytest-tmp-submission` from `backend`: **136 passed, 1 skipped**. The opt-in PostgreSQL integration test was skipped because no disposable integration URL was configured. The suite uses isolated test databases.
- `npm test -- --reporter=dot` from `frontend`: **69 passed, 12 files**.
- `npm run build` from `frontend`: **passed** (`tsc -b && vite build`).
- Docker launch attempt: **not completed**. Docker could not connect to its engine in this environment. No application server, browser workflow, or live database record was exercised in this verification run.

These are software tests, not proof of physical microphone recognition. The current Business Assistant mic interaction has a mocked browser-recognition UI test; actual microphone permission and recognition on the founder's device remain unverified. The frontend tests use simulated component/API behavior. This run did not interact with a running application or inspect persisted records from a launched app. The acceptance report contains dated historical notes with different counts and microphone statements; use the evidence in this section for this run, not older entries, for current claims.

## Current feature status

| Feature | Status | Evidence / limit |
|---|---|---|
| Authenticated business setup and scoped API | VERIFIED | Backend auth/isolation tests; browser registration flow is documented separately in the acceptance report. |
| Five transaction types through parser and explicit draft confirmation | VERIFIED | Backend isolated API workflows and parser tests. |
| Selected Hindi/Gujarati/Indian English phrase normalization | VERIFIED | Automated transcripts and draft workflows for specific phrases only; not general language fluency. |
| Customer receipt classifications, allocation and active receivable/payable calculations | VERIFIED | Automated API/financial regression tests; classifications must be explicitly reviewed. |
| Customer advances and unallocated customer receipts | VERIFIED | Distinct CUSTOMER_RECEIPT classifications, excluded from sales/receivables in covered tests. |
| Supplier advance classification | IMPLEMENTED BUT UNVERIFIED | SUPPLIER_PAYMENT can be classified ADVANCE and dashboard aggregates the remainder as supplier advances; dedicated backend regression coverage was not found. |
| Unpaid expense payable accounting | NOT IMPLEMENTED | Expense rows lack paid/unpaid and supplier link. |
| Business Assistant saved-data queries | VERIFIED | Read-only API tests for supported type/date/balance patterns, including Hindi examples; not arbitrary questions. |
| Business Assistant microphone control | IMPLEMENTED BUT UNVERIFIED | UI test mocks browser recognition, checks locale/transcript and manual Ask action; no actual microphone run. |
| Hindi/Gujarati live recognition and read-back quality | NOT VERIFIED | Parser fixtures are not audio evidence; device, browser, network and speech provider affect results. |
| Complete Hindi/Gujarati translation of every screen | PARTIALLY SUPPORTED | Independent preference controls exist; many pages/actions remain English. |
| Correction/reversal and audit preservation | VERIFIED | Backend action/version/audit tests; operator should inspect proposed action and linked allocations. |
| Inventory quantity from saved item movements | VERIFIED | Backend purchase/sale stock movement tests. This is not a physical stock count. |

Related guides: [command catalogue](ORBIT_VOICE_COMMAND_CATALOGUE.md), [financial workflows](ORBIT_FINANCIAL_WORKFLOWS.md), [app walkthrough](ORBIT_APP_WALKTHROUGH.md), [Assistant guide](ORBIT_BUSINESS_ASSISTANT_GUIDE.md), [demo playbook](ORBIT_YOUTUBE_DEMO_PLAYBOOK.md), and [founder cheat sheet](ORBIT_FOUNDER_CHEAT_SHEET.md).
