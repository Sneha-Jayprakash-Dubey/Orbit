# ORBIT App Walkthrough

The application is a single-page app. Navigation is the horizontal top bar. Pages and labels are currently mostly English even when an interface language preference is selected.

There is no separate **Reports** page and no customer/supplier statement screen in the current navigation. Home provides dashboard summaries, and the Business Assistant answers its bounded query patterns.

## Before sign-in: Register / Login

**Purpose:** create an authenticated user/business or return to it. Registration asks email, password, business name/type and language preferences. Password minimum length and input rules are validated by the backend. **Create account / Sign in** sends the form to the backend. An account is not a public demo user; use your own isolated account. No voice actions exist on this screen.

## Home

**Navigation:** after login, Home is the initial page; click **Home** or the ORBIT wordmark.

**Purpose/output:** introduction, universal voice/typed entry composer, business summary, and recent activity/history shortcut. Summary cards show gross sales/purchases/expenses and calculated customer receivables/supplier payables (additional cards may show advances and unallocated money). The numbers come from authenticated backend calculations, not the browser's own accounting formula.

**Actions:** select recognition language, use the microphone or type a transaction, review/correct the draft, then explicitly confirm or cancel. The read-back voice is best-effort and depends on a system/browser voice. Buttons in the draft review handle corrections and confirmation. A failed API call leaves an error and does not constitute a saved transaction.

## Transactions

**Navigation:** top bar → **Transactions**.

**Purpose:** universal entry point plus a filtered register of sales, purchases, expenses and payments. Filters include type, party, status, date range and min/max amount; the register has previous/next pagination. Row amounts and outstanding balances come from backend records. Use **History** for correction/reversal controls; the Transactions register is not a replacement for audit history.

**Voice/manual:** entry uses the same composer as Home. Filtering and manual corrections are UI actions, not voice commands.

## Payments

**Navigation:** top bar → **Payments**.

**Purpose:** see CUSTOMER_RECEIPT and SUPPLIER_PAYMENT rows separately from gross activity. Columns show type/date/amount/allocated/remaining/classification. **Allocations** opens an allocation proposal panel for linking payment to an eligible existing transaction or releasing a prior allocation. The proposal must be reviewed/approved. **Reverse** opens a safe payment reversal proposal; it is not deletion. This page does not have a separate voice payment editor.

## Business Assistant

**Navigation:** top bar → **Business Assistant**.

**Purpose:** read-only answer to fixed questions over saved records in this business. Choose a suggestion, type, or use the small microphone to fill the question. The mic does not submit. Press **Ask ORBIT**. Answers include a date range, count/amount, methodology and supporting records for handled query classes; unsupported wording returns clarification. See the dedicated guide.

## Inventory

**Navigation:** top bar → **Inventory**.

**Purpose:** show products and recorded quantity derived from explicit stock movements. A quantity is not a physical stock count. Products without movements say no recorded movements. There is no inventory adjustment/count button and no separate voice stock command.

## Entities

**Navigation:** top bar → **Entities**.

Tabs are products, services, customers, suppliers, categories, units and stores. Search filters the visible entity list. The form asks for a name and, depending on type, unit, unit symbol, store address or active flag. **Add** saves the entity and refreshes lists. This screen is manual; it does not edit a saved entity or delete it from the visible component. Creating a product here does not create stock.

## Settings

**Navigation:** top bar → **Settings**.

Edit business name/type; set interface language, recognition language, read-back language and spoken-language preferences; **Save settings** persists business details. Recognition and read-back are distinct. The recognition preference affects the entry composer and the Business Assistant mic. Language settings do not guarantee browser/provider support or translate every UI label.

## History

**Navigation:** top bar → **History**; also available from the Home/Assistant history link.

**Purpose:** confirmed transactions/payments, search/filters, status/details, correction and reversal proposals, and audit history. Inspect the record and linked versions before proposing an action. **Correct** creates a replacement while preserving history; **Reverse** makes the record inactive without physically deleting it. Use **Cancel** only for a draft that has not been confirmed. The audit list is the append-only record of actions/approvals.

## Global controls and limitation

The header shows business identity and **Sign out**. Screen/data loading and API errors appear in status/error messages. Most page content is still English. Always verify a transaction in History and its appropriate balance before relying on it. See [Complete User Manual](ORBIT_COMPLETE_USER_MANUAL.md).
