# Business Assistant Guide

## What it is

The Assistant is a deterministic, read-only HTTP route (`POST /api/business-assistant/query`) behind the existing login. It scopes every query to the authenticated business, reads persisted transactions/payments, excludes reversals, and returns answer metadata plus supporting rows. It does not call an LLM or execute generated SQL. It is a phrase router, not an open-ended chatbot.

The input field and suggestions follow interface language. The microphone uses the independent recognition-language preference, inserts text, and waits for **Ask ORBIT**. Answers are displayed as text; the Business Assistant does not speak the answer aloud. Hindi suggestions and Hindi route patterns are covered by regression tests. Real Hindi microphone recognition is not verified. Some methodology, clarification and navigation copy may remain English.

## Supported question families

The parser matches keywords anywhere in the question, then chooses a fixed transaction type. If no type can be selected it responds `NEEDS_CLARIFICATION`, not a fabricated zero. If no period is found, the default is the current calendar month through today.

| Ask this (examples) | Query class and meaning | Answer/source/method |
|---|---|---|
| `How much did I sell this month?` / `इस महीने मैंने कितनी बिक्री की?` | SALE for this month. | Sum amount of persisted, non-reversed sales in date range; records include date, total, outstanding and description/party identifiers. Receipts are not sales. |
| `How much did I spend today?` / `आज मैंने कितना खर्च किया?` | EXPENSE for today. | Sum active persisted expense records; supporting expense rows. Not a claim about cash paid or profit. |
| `Show all purchases from last month` / `पिछले महीने की सभी खरीद दिखाएँ` | PURCHASE for previous calendar month. | Sum active purchase bills and return rows. The route calls this amount total; it does not calculate profit or inventory cost. |
| `How much money did I receive today?` / `आज मुझे कितना पैसा मिला?` | CUSTOMER_RECEIPT for today. | Sum active customer receipt records. This is collection, not sale/revenue. Allocated and classification details are in source rows. |
| `How much do I owe suppliers?` | All active purchase payables. | Sum outstanding amounts on active PURCHASE rows after active supplier-payment allocation events; fully settled/reversed rows excluded. Date range is ALL. |
| `How much does Asha Stores owe me?` / `How much does Asha Stores owe?` | Customer receivable, optionally matched to exact saved customer name. | Sum outstanding on active SALE rows after receipt allocations. Date range is ALL. Supporting rows show party and outstanding amounts. |
| `How much do I owe North Supply?` | Supplier payable, optionally matched to saved supplier name. | Same payable calculation filtered to that supplier. Date range is ALL. |
| `How much were sales today?`, `What are my sales this week?`, `How much did I sell last month?` | SALE with today / this week / last month period cue. | Same persisted, non-reversed records and date range rules as above. |
| `What expenses did I record today?` | EXPENSE, today. | Fixed router recognizes expense/spend plus time cue; returns amount and expense rows, not paid/unpaid status. |

Question family tokens include English sales/sell/sold; purchase/purchases; expense/spend/spent; receipt/received/receive; supplier payment/paid to supplier; date cues today, this week, this month, last/previous month. Current code also has selected Hindi and Gujarati terms for transaction type and periods. Coverage is not equivalent to broad language understanding; use the suggested/tested phrasings.

## Unsupported or limited questions

- `How much profit did I make?` is unsupported: cost/margin data is insufficient.
- `What are my unpaid expenses?` intentionally returns clarification because expense rows have no paid/unpaid or supplier link.
- `Which transactions were recorded today?` / `Show everything today` has no requested transaction category, so it returns clarification.
- Customer balance matching uses customer-owed language such as `owe me`, `owes me`, `receivable(s)`, `customer outstanding`, or a saved party name with an owe cue. Supplier balance uses `owe supplier(s)`, supplier payable(s), `how much do I owe`, or saved supplier name with owe/payable cue. Do not assume arbitrary Hindi balance grammar or a nickname will match.
- It does not answer inventory questions, export full statements, infer allocations, query arbitrary date expressions, or run arbitrary SQL.
- Results are limited to 100 source rows; the response says when truncated. The UI currently renders returned record IDs/date/party/type/amount and outstanding where present.

## Read the answer correctly

`total_paise` is integer paise (divide by 100 for rupees). `record_count` is source row count. `date_range` is explicit. `methodology` states the calculation. `records` are the saved rows. For balances the total is outstanding amount after allocations, not original bill amount or collections. For period receipts the total is collected cash; for sales the total is gross sale amount. Never label either as profit.

## Test evidence

Backend API tests cover persisted English sales/receipt/customer balance/supplier balance, clarification and unpaid-expense handling. A regression covers four Hindi examples: sales this month, expense today, purchases last month, and receipts today, checking returned type, total, and row count against isolated test records. This verifies API/parser results, not actual speech recognition. See the [acceptance report](SUBMISSION_ACCEPTANCE_REPORT.md) for broader evidence and limits.
