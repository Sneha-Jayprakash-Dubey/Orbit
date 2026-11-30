# ORBIT Founder Cheat Sheet

## Start and login

From the repository root, use `docker compose up --build` (requires Docker Desktop). Open `http://localhost:8080` unless `HOST_PORT` says otherwise. Check `docker compose ps` and `http://localhost:8080/api/health`. Register a fictional test business or sign into your own account. Do not use production records for a demo.

## Where to go

- **Home**: start a transaction and see dashboard/recent activity.
- **Transactions**: same entry plus filtered register.
- **Payments**: receipts, supplier payments and allocations.
- **History**: confirmed records, corrections/reversals, audit trail.
- **Business Assistant**: ask a supported read-only question.
- **Entities**: manually add customers, suppliers, products, services, units, categories and stores.
- **Inventory**: recorded movement-derived quantities.
- **Settings**: interface, recognition and read-back preferences.

## Language and microphone

In **Settings**, set Interface language separately from Recognition language and Read-back language. Recognition `en/hi/gu` maps to browser locales `en-IN/hi-IN/gu-IN`. On Home/Transactions, press the entry microphone and inspect transcript/review before confirmation. In Business Assistant the small mic fills the question box; press **Ask ORBIT** afterward. Microphone access and actual Hindi/Gujarati recognition on your device are not verified by mocked tests. If it fails, type the question/command instead.

## Ten test-backed commands

These are parser examples; none save until you review and confirm. Party names need to match/add to the business records where applicable.

1. `sold ₹1,250 to Asha Stores on 2026-11-28` → SALE.
2. `bought Rs 1,250 from North Supply on 2026-11-28` → PURCHASE.
3. `expense ₹250 for delivery on 2026-11-28` → EXPENSE.
4. `received ₹500 from Asha Stores on 2026-11-28` → CUSTOMER_RECEIPT; choose allocation/classification.
5. `paid INR 500 to North Supply on 2026-11-28` → SUPPLIER_PAYMENT.
6. `For delivery, I spent Rs 250 today.` → EXPENSE, ₹250, description delivery.
7. `We got Rs 1000 from Asha stores.` → CUSTOMER_RECEIPT, ₹1,000; date/classification remain for review.
8. `Sold 2 kg of kaju katli for 1200 rupees.` → SALE, ₹1,200 total, 2 kg; product proposal/review may be needed.
9. `આજે એક કિલો કાજુ કતરી બારસો પચાસ રૂપિયામાં વેચાઈ ગઈ` → Gujarati SALE, ₹1,250, 1 kg, in the isolated parser-to-save regression. Verify the proposed product, date and stock review before confirm.
10. `आज नोट सप्लाई को पाँच सौ रुपये दिए` → SUPPLIER_PAYMENT in multilingual tests; review supplier and date.

Parser tests prove interpretation, not real speech recognition. For extra tested Hindi/Gujarati examples, open [the command catalogue](ORBIT_VOICE_COMMAND_CATALOGUE.md).

## Save, fix, cancel, find

Read the original transcript and check transaction type, party, amount, date, product/quantity and payment follow-up. Change fields on the draft when needed. Use **Cancel** to abandon an unconfirmed draft. Use explicit **Confirm/Save** only after review. Confirmed entries appear in **History**. For an incorrect confirmed record, use History/Payments to propose a correction or reversal with reason, review linked allocations and approve; do not expect deletion.

## Ask the Assistant

Use: `How much did I sell this month?`, `How much did I spend today?`, `Show all purchases from last month`, `How much money did I receive today?`, `How much does Asha Stores owe me?`, or `How much do I owe North Supply?`. Read the date range and source row. Sales are not receipts; receipt totals are collections, not revenue; none is profit. Unsupported questions return clarification, not an inferred answer. See [Assistant guide](ORBIT_BUSINESS_ASSISTANT_GUIDE.md).

## Common recovery

- Wrong transcript/amount: edit it before saving; if ambiguous, cancel and re-enter.
- Browser has no speech recognition: type instead; do not claim a voice take.
- “Not allowed”: grant microphone permission and retry.
- Contact/product not found: add it manually in Entities, then retry/review.
- Payment does not reduce a balance: open Payments → Allocations; a receipt/payment is not automatically linked.
- Assistant asks for clarification: use a listed wording; unpaid expenses/profit are not supported.
- App/API error: check container status/health; preserve the database volume. Never use `docker compose down -v` as a routine fix.

## Solo-founder next steps (proposed, not completed)

- **Days 1–30:** interview about 10 owner-operated retailers. Observe how they record a sale, customer payment and expense today. Ask which one task they would trust a prototype to handle. Do not collect real financial records; use fictional examples unless a pilot owner explicitly agrees.
- **Days 31–60:** invite up to 3 suitable shops to try one narrow workflow with fictional or consented data. Sit beside each user, observe transcript corrections and confirmation, and record whether they return without prompting. Stop expanding scope if the core record is not trusted.
- **Days 61–90:** fix the most common reliability issue, repeat the workflow with the same pilot users, and ask whether they would keep using it and what they would pay for. Seek referrals only if a user reports clear value. Treat 10 active customers as a later target, not current traction.

Before building more pages, validate correct classification, amount review, persistence, and repeat usage. Keep live voice, multilingual recognition quality, production security, and willingness to pay as open questions until measured.
