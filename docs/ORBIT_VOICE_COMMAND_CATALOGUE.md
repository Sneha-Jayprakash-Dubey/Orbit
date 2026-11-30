# ORBIT Voice and Typed Command Catalogue

## How to read this catalogue

These examples describe the deterministic parser and tests in this repository. They are not a promise that every grammatical variation works. The microphone only supplies a transcript; the backend parser does the classification. Typed phrases and spoken phrases follow the same parser after transcription. Amounts are represented internally in paise (100 paise = ₹1). A phrase being understood does not mean a record was saved: review and explicit confirmation are required.

### Verified transaction examples

| Category / type | Exact tested phrase | Language | Expected classification and extracted fields | Follow-up / confirmation and result | Automated evidence |
|---|---|---|---|---|---|
| Sale | `Sold 2 kg of kaju katli for 1200 rupees.` | Indian English | SALE; ₹1,200 total; proposed product `kaju katli`; 2 kg. No per-unit price is invented. | Add/confirm date and product identity/stock; review item, then confirm. Writes SALE, item and stock movement. | Parser and full draft-confirm-history tests. |
| Sale | `2 किलो Kaju Katli 1200 रुपये में बेचा` | Hindi (`hi-IN`) | SALE; ₹1,200; product candidate Kaju Katli; quantity 2 kg. | Review required; current parser's documented test does not establish every party/date workflow. | Multilingual parser test asserts intent, amount, product, quantity and total. |
| Sale | `2 કિલો Kaju Katli 1200 રૂપિયામાં વેચ્યો` | Gujarati (`gu-IN`) | SALE; ₹1,200; product candidate Kaju Katli; quantity 2 kg. | Review required. | Multilingual parser test asserts intent, amount, product, quantity and total. |
| Purchase | `bought Rs 1,250 from North Supply on 2026-11-28` | Indian English | PURCHASE; ₹1,250; supplier North Supply; explicit date. | Confirm supplier/date/amount; if item quantity is not supplied it is a bill total without item stock detail. | Five-intent parser test. |
| Purchase | `purchase of Rs 150 for milk` | Indian English | PURCHASE; ₹150 total; description `milk`; no supplier or quantity is inferred. | Choose a supplier and state whether it was paid in full, partly, or not yet; review and confirm. No stock movement is created without a product-linked quantity. | `test_simple_purchase_note_keeps_description_and_requires_supplier_review` checks parser output and the confirmed saved record using isolated test data. |
| Purchase | `North Supply से 2 किलो Kaju Katli 1200 रुपये में खरीदा` | Hindi (`hi-IN`) | PURCHASE; ₹1,200; supplier text is retained/resolved where available; proposed product/quantity. | Review supplier, item, date; confirm. | Multilingual parser test verifies intent/amount/product/quantity. |
| Purchase | `North Supply થી 2 કિલો Kaju Katli 1200 રૂપિયામાં ખરીદ્યું` | Gujarati (`gu-IN`) | PURCHASE; ₹1,200; product candidate Kaju Katli; 2 kg. | Review required; confirm after product/supplier/date checks. | Multilingual parser test verifies intent/amount/product/quantity. |
| Expense | `For delivery, I spent Rs 250 today.` | Indian English | EXPENSE; ₹250; description `delivery`; today. No customer/supplier. | Review description, date and amount; confirm. | Intent detection test and full create/dashboard test. |
| Expense | `डिलीवरी के लिए दो सौ रुपये खर्च किए` | Hindi (`hi-IN`) | EXPENSE; ₹200; description inferred from the phrase. | Review date and amount; if date is absent the draft requires it. Confirm. | Multilingual parser test asserts type, amount and a description. |
| Expense | `delivery માટે બે સો રૂપિયા ખર્ચ કર્યો` | Gujarati (`gu-IN`) | EXPENSE; ₹200; description `delivery`. | Review and confirm. | Multilingual parser test asserts type, amount and description. |
| Customer receipt | `We got Rs 1000 from Asha stores.` | Indian English | CUSTOMER_RECEIPT; ₹1,000; Asha Stores. No date or allocation is invented. | Choose receipt classification / allocation explicitly and supply a date; confirm. | Parser-only and explicit draft/confirm test. |
| Customer receipt | `Asha Stores से एक हजार रुपये मिले` | Hindi (`hi-IN`) | CUSTOMER_RECEIPT; ₹1,000; Asha Stores. | Review classification, date and whether to allocate; confirm. | Multilingual parser test. |
| Customer receipt | `Asha Stores થી એક હજાર રૂપિયા મળ્યા` | Gujarati (`gu-IN`) | CUSTOMER_RECEIPT; ₹1,000; Asha Stores. | Review classification and date; confirm. | Multilingual parser test. |
| Supplier payment | `paid INR 500 to North Supply on 2026-11-28` | Indian English | SUPPLIER_PAYMENT; ₹500; North Supply; explicit date. | Review payment, supplier and date; if allocating, use Payments allocation proposal separately. Confirm. | Five-intent parser test. |
| Supplier payment | `North Supply को पाँच सौ रुपये दिए` | Hindi (`hi-IN`) | SUPPLIER_PAYMENT; ₹500; supplier North Supply. | Review date and payment; confirm. Any allocation is a separate approved action. | Multilingual parser test. |
| Supplier payment | `North Supply ને પાંચસો રૂપિયા આપ્યા` | Gujarati (`gu-IN`) | SUPPLIER_PAYMENT; ₹500; supplier North Supply. | Review date and payment; confirm. | Multilingual parser test. |

The regression `test_plain_language_transaction_examples_keep_classification_and_source` runs five representative Hindi/Gujarati/Indian English commands against isolated API test businesses. It checks source transcript, language/locale, intent, amount/date and party where relevant; it then completes missing review choices, confirms a draft, and checks the saved row and the applicable dashboard balance. For product sales it prepares isolated stock movements. This is parser plus backend workflow evidence, not a real human speaking into a microphone. The broader `test_end_to_end_each_intent_from_interpretation_to_ledger_and_dashboard` covers the five transaction intents using English examples. Other multilingual rows are parser tests and are not all independently saved.

## Parser boundaries

- Intent cues are bounded verb/phrase patterns (for example `sold`, `bought`, `spent`, `received`, `paid`). Number words normalize only when adjacent to recognized currency/measurement cues; arbitrary number-like party names should not be treated as amounts.
- Product quantity extraction currently handles a narrow pattern such as `2 kg of <product> for <amount>` and matching units. It resolves known products by name; unknown names are proposed for review. It does not support a full free-form multi-line invoice.
- Date extraction is a bounded English date grammar, including ISO dates, common numeric dates, month names, today/yesterday. Hindi/Gujarati date wording may be normalized only for specific phrases; manually check the actual draft date.
- Ambiguous intent, unsupported grammar, unknown entity, invalid amount/date, or missing fields yields an incomplete/clarification response. No transaction is written by `/api/voice/interpret`.
- Browser speech recognition can alter the transcript. Review the transcript and extracted fields before confirmation.

## Categories that are not voice commands

| Requested area | Actual current support |
|---|---|
| Customer advance | Stored as a `CUSTOMER_RECEIPT` with classification `ADVANCE`. It is not a separate transaction intent. The receipt must be explicitly classified/reviewed. |
| Unallocated receipt | Stored as `CUSTOMER_RECEIPT` classified `UNALLOCATED`; no sale allocation is implied. |
| Supplier advance | No distinct voice intent, but the SUPPLIER_PAYMENT review form supports classification `ADVANCE`; the dashboard sums the remaining balance under supplier advances. This path has UI/aggregation code but no dedicated backend regression was found, so classify it as implemented but unverified. It is not a purchase or payable. |
| Correction | Not a natural-language command. Use History, propose a `CORRECT_TRANSACTION` or `CORRECT_PAYMENT` action, give a reason, review, then confirm/approve with current versions. |
| Reversal/cancellation | Not a spoken command. Cancel a draft from its review. Reverse a confirmed transaction/payment through the History/Payments action proposal. Original record remains in history. |
| Customer/supplier operations | Manual CRUD in Entities. No voice-created contacts workflow is advertised as a general operation. A transaction may propose a new counterparty for review. |
| Inventory operations | Manual product/service setup in Entities. Stock movements arise from confirmed product-linked purchases/sales; there is no separate voice stock-count or adjustment command. |

## Useful commands that are not verified

Do not assume that phrases like `I owe supplier...`, `change yesterday's sale`, `delete this bill`, `add 10 units to stock`, or an arbitrary multi-transaction story work through the voice parser. Use the documented UI workflow or expect clarification. See [financial workflows](ORBIT_FINANCIAL_WORKFLOWS.md) and [Business Assistant patterns](ORBIT_BUSINESS_ASSISTANT_GUIDE.md).
