# ORBIT MVP Technical Specification

## Scope and constraints

ORBIT is a local-demo, voice-first business operations assistant. Its MVP implements one universal voice-entry workflow for sale, purchase, expense, customer receipt, and supplier payment. Typed entry is always available. Browser speech recognition is feature-detected and locale-selectable; real locale availability varies and no multilingual accuracy claim is made. Parsing is deterministic and English-only.

Use fictional values in tests and demos. Local email/password authentication is required; no third-party credentials, paid APIs, or external business integrations are required. New businesses start empty. The app does not record or store raw audio on its backend. Ambiguous names require a user selection. Missing values are never inferred.

Existing and proposed entities share the same draft review. Unknown customer/supplier names become proposed entity payloads rather than automatic matches. Unknown product names become proposed products or services with a required unit label. Walk-in sales may omit a registered customer. Draft confirmation atomically creates approved proposed entities and the ledger record. Manual customer, supplier, product, category, unit and store APIs use normalized duplicate prevention. Local email/password authentication, persistent sessions and business memberships are implemented. Login lists the businesses available to the account and requires a selection when there is more than one. Every business-owned read/write API validates the authenticated membership and selected business ID; a missing selection for a multi-business account is rejected.

The browser UI and transaction interpreter are English only. The voice composer exposes browser recognition locale choices: English `en-IN`, Hindi `hi-IN`, Gujarati `gu-IN`, Marathi `mr-IN`, and Hinglish `hi-IN`. Each selector option has a distinct UI value; Hindi and Hinglish both configure the browser locale as `hi-IN`. A browser constructor probe verified those configured values. Locale selection changes recognition configuration, not transaction interpretation; language availability and network processing vary by browser/provider. No speech model or offline path is bundled. Hindi, Gujarati, Marathi and Hinglish interpretation are unsupported. In a live English Chrome run on 2026-11-28, receipt and sale speech produced editable drafts. The sale was confirmed through the UI and appeared in history; the receipt draft was confirmed through same-origin API after explicit date and remainder choices. The receipt's UI confirmation button was not verified.

### Business model hypothesis

An unvalidated hypothesis is a per-business subscription. No price, free/paid tier, willingness-to-pay result, customer discovery, pilot or revenue has been established.

## Money, dates, and inventory

Money is stored and sent as integer paise. Amounts accept ungrouped digits, Western comma grouping (for example `125,000.50`), or Indian comma grouping (for example `1,25,000.50`), with at most two decimal places. `Rs`, `INR`, and `₹` prefixes and a trailing `rupees` suffix are supported. Malformed grouping, excess precision, and partial matches of invalid amounts are rejected; parsing converts directly to integer paise without floating point. Timestamps are UTC; business dates are explicit dates displayed in Asia/Kolkata. `today` and `yesterday` are resolved in Asia/Kolkata when interpreted. Missing and unsupported dates require clarification.

Quantities are integer milli-units, with no more than three decimal places. Product-linked items require a product, quantity and explicit positive line total. If the speaker provides a per-unit price, it is stored in integer paise and the line total is calculated exactly. If only quantity and a total are spoken, the line stores that explicit total and a null unit price; ORBIT never derives or invents a rate. Proposed products and quantities stay editable in the draft and only become catalog/transaction records after explicit confirmation. For lines with a stated unit price, for nonnegative values:

```text
line_total_paise = floor((quantity_milli * unit_price_paise + 500) / 1000)
transaction_total_paise = sum(line_total_paise)
```

Only product-linked item rows are allowed. The MVP parser supports at most one product line per command. If an explicit transaction total differs from the calculated item total, the persisted draft retains both totals and remains incomplete. The user must explicitly choose the calculated item total or adjust quantity/price until the items reconcile to the stated total. Confirmation is blocked until that resolution is saved; no quantity, price, or total is silently adjusted. Amount-only sale/purchase records have no item rows and require an explicit amount. Stock changes only for product-linked items with explicit quantities.

## Balances and allocations

Only active, non-reversed transactions and payments contribute:

```text
net allocation(payment, transaction) = sum(ALLOCATE) - sum(RELEASE)
sale outstanding = sale total paise - net allocations to sale
customer receivables = sum(active sale outstanding)
purchase outstanding = purchase total paise - net allocations to purchase
supplier payables = sum(active purchase outstanding)
unallocated remainder = payment amount paise - sum(net allocations from payment)
advance balance = sum(unallocated remainder explicitly classified ADVANCE)
```

Unallocated remainder explicitly classified `UNALLOCATED` is reported separately. Advances are shown separately and never silently netted against invoices. A payment must belong to the same party as every transaction to which it is allocated; a payment may be split across multiple eligible transactions. Allocation sums cannot exceed the payment remainder or transaction outstanding.

Payment drafts remain incomplete until their remaining amount is explicitly classified `ADVANCE` or `UNALLOCATED`. The classification applies to the remainder after allocations. Initial payment confirmation records the payment and disposition; allocation to existing transactions is a separate proposed action and approval.

Allocation history is append-only. An `ALLOCATE` event has no release reference. A `RELEASE` event has a required `reverses_allocation_event_id`, referencing an `ALLOCATE` event for the same payment/transaction. Each allocation can be released at most once; a release must equal the original allocation amount. To reduce an allocation, release the full original and create a replacement allocation.

Expenses affect expense totals only. They do not create payables, payments, or stock movements.

## Corrections, reversals, permissions

Posted records are never directly edited or deleted. A correction is a Level 2 proposed replacement; approval records a reversal of the original and the replacement atomically. All active allocations must first be released. A transaction reversal is Level 3 and requires a separate explicit confirmation followed by approval. It excludes the original from active totals and counteracts its stock movements. Payment reversal is also Level 3; it releases active allocations and excludes the payment from balances. Original rows remain in history.

Stock validity is evaluated against the final result of the entire atomic correction or reversal, not an intermediate inverse movement. Reject an operation if its final stock would be negative.

These are distinct user decisions:

1. Initial record confirmation creates a new business record from the exact reviewed draft.
2. Existing-record modification approval applies the exact proposed action at the current record versions.
3. Destructive-action confirmation is a separate explicit confirmation, followed by action approval.

Every action stores canonical immutable JSON and its SHA-256 hash, plus every target record version. Approval recomputes the hash and validates all versions and business constraints inside the approval database transaction. Stale proposals cannot be applied and must be recreated.

### Draft states

```text
INCOMPLETE <-> READY -> CONFIRMED
                    \-> CANCELLED
INCOMPLETE ---------> CANCELLED
```

Interpretation is in-memory and performs no write. Invalid amount tokens are returned as blocking parse ambiguity and cannot become confirmable drafts. Draft persistence is separate from the ledger. An unresolved item-total conflict stores `stated_total_paise` and `item_total_resolution` in the draft JSON; the resolution is either `USE_ITEM_TOTAL` or `USE_STATED_TOTAL`. For `USE_STATED_TOTAL`, item calculations must equal the stated total. Editing increments the draft version and payload hash. Confirmation requires current version/hash and revalidates the exact reviewed transaction payload; any edit invalidates the previous review. Confirmed and cancelled drafts are terminal.

### Action states

```text
PROPOSED -> APPLIED | CANCELLED | STALE
PROPOSED -> DESTRUCTIVE_CONFIRMED -> APPLIED | CANCELLED | STALE
```

Level 3 confirmation does not apply the action. Action approval and draft confirmation are idempotent: a retry with the same request returns the already-created result without duplicate records or events. A different hash/version against a terminal resource returns `409`.

## Audit and database initialization

The fixed actor is `local-demo-user`, visibly identified as a local demo actor. It is not authenticated identity. Audit events contain actor, UTC timestamp, action, target, before/after values, and approval reference. The application writes each audit event in the same transaction as the business change and exposes no mutation endpoint.

PostgreSQL triggers reject `UPDATE` and `DELETE` on `audit_events`, `payment_allocations`, `transaction_reversals`, `payment_reversals`, and `stock_movements`. Triggers are installed at database initialization. Database administrators can still alter triggers or data directly, so this is not tamper-proof.

PostgreSQL is the runtime database for development and production. Startup uses SQLAlchemy `create_all` to create missing tables and then installs PostgreSQL append-only triggers. The seed function is currently a no-op; new businesses start empty. The previous SQLite installation can be copied using `backend/scripts/migrate_sqlite_to_postgres.py`; it creates a timestamped SQLite backup first, refuses to merge into a non-empty PostgreSQL database, and copies rows in one PostgreSQL transaction. SQLite remains available for fast unit and legacy-migration tests only. The project does not yet use Alembic; `create_all` does not alter existing schemas, so future relational schema changes need explicit data-preserving migrations.

### Authentication and security limits

Passwords are stored as salted PBKDF2-HMAC-SHA256 hashes (240,000 iterations). Sessions use random tokens whose SHA-256 hashes are stored in PostgreSQL; the HttpOnly, SameSite=Lax session cookie expires after 30 days. Logout revokes the active session. Cookie `Secure` is enabled in production mode and disabled for local HTTP development. Cookie-authenticated mutations require a double-submit CSRF token and reject cross-site fetch metadata/origins. Login attempts are limited to five failures per account per 15-minute window, with throttle state stored in PostgreSQL. Owners manage entities, settings, memberships, corrections and reversals; staff can read and create/confirm transaction drafts. Focused tests cover these controls, but they do not constitute a production security review. Production requires HTTPS and a trusted reverse proxy.

## Parser grammar

Supported amount-only forms:

- `sold ₹1250 to Asha Stores on 2026-11-28`
- `bought ₹1250 from North Supply on 2026-11-28`
- `expense ₹250 for delivery on 2026-11-28`
- `received ₹500 from Asha Stores on 2026-11-28`
- `paid ₹500 to North Supply on 2026-11-28`
- `Asha Stores sent me Rs 1050 today`
- `For delivery, I spent Rs 250 today`

Supported product form:

- `sold 2 kg rice at ₹625 each to Asha Stores on 2026-11-28`
- `bought 2 kg rice at ₹625 each from North Supply on 2026-11-28`

Intent verbs may appear before or after the named party; conflicting intent verbs are returned as an ambiguous intent and are never guessed. Customer and supplier names resolve against existing records after case-folding and punctuation/whitespace normalization. A named but unknown party is returned as `unknown_entity`; no demo entity is substituted. Product names use the same safe normalization, but product units must match the selected product's `unit_label` exactly, case-insensitively. No unit conversion is performed. If an item-shaped phrase names no existing product, interpretation returns an `UNKNOWN_PRODUCT` diagnostic and does not promote the unit price to a transaction total or create a draft. The voice composer retains the original recognition result separately from the editable command; the current edited command is always the text submitted for interpretation.

Amounts accept `₹`, `Rs`, `INR`, or a trailing `rupees`, at most two decimals. Quantities accept at most three decimals. Dates accept ISO date, day-first `DD-MM-YYYY`/`DD/MM/YYYY`, `28 November 2026`, `November 28, 2026`, `today`, or `yesterday`; relative dates use Asia/Kolkata. English only.

Interpretation reports `parse_status` (`PARSED`, `PARTIAL`, `UNSUPPORTED`) and `field_resolution_status` (`RESOLVED`, `MISSING`, `AMBIGUOUS`); structured ambiguity diagnostics include codes such as `UNKNOWN_PRODUCT`. It does not report a confidence score.

## API contract

JSON amounts are integer paise; dates use `YYYY-MM-DD`; timestamps are UTC ISO-8601. Common error shape:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The draft is missing required information.",
    "details": [{ "field": "customer_id", "reason": "required" }]
  }
}
```

| Endpoint | Success | Errors / behavior |
|---|---:|---|
| `GET /api/health` | 200 | 503 if database unavailable |
| `GET /api/dashboard/summary` | 200 | Gross active transaction totals are separate from outstanding balances, advances, and unallocated amounts |
| `GET /api/customers`, `/api/suppliers`, `/api/products` | 200 | Existing reference data only |
| `POST /api/voice/interpret` | 200 | Unsupported commands return `intent: null`, `parse_status: "UNSUPPORTED"`, and `missing_fields: ["intent"]`; unknown products, unknown/ambiguous parties, invalid amounts/dates, and conflicting intents are returned as blocking ambiguity diagnostics. Interpretation never writes |
| `POST /api/drafts` | 201 | Stores proposal only; payment drafts and unresolved item-total conflicts are incomplete |
| `PATCH /api/drafts/{id}` | 200 | 404 missing, 409 stale/terminal, 422 invalid fields; updates invalidate the previous review |
| `POST /api/drafts/{id}/confirm` | 201 | 404 missing, 409 stale/terminal, 422 incomplete/invalid; idempotent retry |
| `GET /api/transactions` | 200 | Optional type/date filters |
| `GET /api/transactions/{id}` | 200 | 404 missing |
| `GET /api/payments` | 200 | Allocations and remaining disposition are shown |
| `POST /api/actions/propose` | 201 | No business write |
| `POST /api/actions/{id}/confirm` | 200 | Level 3 only; 409 stale/terminal, 422 bad phrase |
| `POST /api/actions/{id}/approve` | 200 | 404 missing, 409 stale/conflict, 422 invalid hash/confirmation; idempotent retry |
| `POST /api/actions/{id}/cancel` | 200 | 404 missing, 409 terminal |
| `GET /api/audit` | 200 | Read-only, paginated |

### Example interpretation

Request:

```json
{ "transcript": "sold Rs 1250 to Asha Stores on 2026-11-28", "locale": "en-IN" }
```

Response:

```json
{
  "intent": "SALE",
  "fields": {
    "customer_id": "cust_01",
    "amount_paise": 125000,
    "business_date": "2026-11-28",
    "items": []
  },
  "parse_status": "PARSED",
  "field_resolution_status": "RESOLVED",
  "missing_fields": [],
  "ambiguities": []
}
```

Unsupported interpretation response (also HTTP `200`):

```json
{
  "intent": null,
  "fields": { "items": [] },
  "parse_status": "UNSUPPORTED",
  "field_resolution_status": "MISSING",
  "missing_fields": ["intent"],
  "ambiguities": []
}
```

An item-total conflict response retains the calculated item total in `fields.total_paise` and the spoken total in `fields.stated_total_paise`. The resulting draft is `INCOMPLETE` until `item_total_resolution` is explicitly saved.

### Example draft confirmation

Request:

```json
{ "expected_version": 2, "payload_hash": "sha256:..." }
```

Response:

```json
{
  "draft_id": "draft_01",
  "status": "CONFIRMED",
  "record": { "id": "txn_01", "type": "SALE", "total_paise": 130000 },
  "audit_event_id": "audit_01"
}
```

A repeated identical request returns the same record and event identifiers. The endpoint must not create duplicates.

### Example multi-transaction allocation action

Proposal request:

```json
{
  "kind": "ALLOCATE_PAYMENT",
  "payment_id": "pay_01",
  "allocations": [
    { "transaction_id": "txn_01", "amount_paise": 30000 },
    { "transaction_id": "txn_02", "amount_paise": 20000 }
  ],
  "target_versions": { "pay_01": 1, "txn_01": 1, "txn_02": 1 }
}
```

Approval request:

```json
{
  "payload_hash": "sha256:...",
  "expected_versions": { "pay_01": 1, "txn_01": 1, "txn_02": 1 }
}
```

The backend validates party ownership, outstanding amounts, payment remainder, event uniqueness, and versions inside the same atomic approval transaction.

## Home summary definition

Dashboard fields are separate, never netted together:

- `sales_total_paise`: gross total of active sales.
- `purchase_total_paise`: gross total of active purchases.
- `expense_total_paise`: gross total of active expenses.
- `customer_receivables_paise`: active sale outstanding balances.
- `supplier_payables_paise`: active purchase outstanding balances.
- `customer_advances_paise`, `supplier_advances_paise`: explicitly classified advance remainders.
- `customer_unallocated_paise`, `supplier_unallocated_paise`: explicitly unallocated remainders.

Payments never increase sales/purchase totals. Reversed transactions/payments are excluded from active totals but remain visible in history.

## Docker Compose

Compose is authoritative and includes a PostgreSQL service. PostgreSQL is used in development and production.

- `postgres`: PostgreSQL on the private network with a named persistent data volume and readiness health check.
- `backend`: FastAPI on internal `8000`; startup initializes schema and triggers. New businesses are empty; imported legacy records are preserved. Health check validates API and database readiness.
- `frontend`: production React/Vite build served by Nginx on container port `80`, published on host port `8080`. Nginx proxies `/api` to `backend:8000` on the Compose network.
- `orbit_net`: private frontend/backend/database network; backend and database ports are not host-published.
- `orbit_postgres_data`: named PostgreSQL data volume.
- `orbit_sqlite_data`: retained as a read/write source only for the optional one-time SQLite importer; it is not used at runtime.
- Frontend waits for backend health. A local `.env` is required to supply a PostgreSQL password; never commit it.

Required checks:

```powershell
docker compose up --build
docker compose ps
curl.exe http://localhost:8080/api/health
docker compose restart backend
curl.exe http://localhost:8080/api/health
docker compose down
```

Capture existing record IDs and totals, restart the backend, and verify those same records remain unchanged in PostgreSQL. Do not create or delete financial records solely for this persistence check, and do not use `docker compose down -v`.

## Verification requirements

Backend tests cover all five parser intents, exact API extraction of ungrouped/Western/Indian grouped amounts, malformed grouping and precision rejection, missing/ambiguous fields, Asia/Kolkata relative dates, item rounding and reconciliation, blocking item-total resolution through attempted confirmation, payment classification, partial and multi-transaction allocations, party/over-allocation checks, release reference and duplicate-release rules, reversals/corrections, final stock validation, audit triggers, rollback, stale approvals, idempotent draft/action retries, and interpretation-only no-write behavior.

Frontend tests cover exact decimal-string conversions and line rounding, invalid allocation/correction/draft input rejection, conflict review and resolution, microphone detection, typed fallback, transcript editing, confirmation feedback after refresh failure, cancellation, errors, and the distinct permission events.

The opt-in PostgreSQL integration test verifies actual connection, startup schema and triggers, authentication, transaction confirmation, and dashboard totals when `ORBIT_TEST_POSTGRES_URL` points to a dedicated test database. Docker checks verify Compose startup, frontend-to-backend communication, port `8080`, and PostgreSQL persistence after restart. Chrome desktop live speech must be tested before claiming the voice demo works.


## Current documentation crosswalk (2026-11-29)

This specification retains historical English-only/parser wording. For current status, see [documentation index](README.md), [multilingual strategy](06_MULTILINGUAL_PRODUCT_STRATEGY.md), and [implementation status](IMPLEMENTATION_STATUS.md). PostgreSQL is the approved dev/prod runtime; SQLite is test/import-only. Historical details above are preserved rather than silently rewritten.
