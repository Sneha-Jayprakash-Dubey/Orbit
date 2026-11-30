# ORBIT Financial Workflows (Plain Language)

## The basic distinction

- **Sale**: goods/services sold. It records business activity and can create a customer receivable when unpaid or partly paid.
- **Customer receipt**: money received from a customer. It is a payment record, not another sale. It only reduces a sale's receivable when allocated to that sale.
- **Customer advance**: a customer receipt explicitly classified as `ADVANCE`; money arrived before it is matched to a sale. It must not inflate sales or receivables.
- **Unallocated receipt**: a customer receipt explicitly classified `UNALLOCATED`; the system has not linked it to a sale or treated it as an advance. It remains separately visible and is not a receivable.
- **Purchase**: goods bought from a supplier. It can create a supplier payable when unpaid/part-paid. Item-linked purchases can add recorded stock.
- **Supplier payment**: money paid to a supplier. It is not a purchase. It reduces purchase payable only through an allocation to the purchase.
- **Supplier advance**: a SUPPLIER_PAYMENT can be classified `ADVANCE`; its remaining amount is aggregated in the dashboard's supplier-advances figure and does not become a purchase/payable. There is no separate voice intent, and a dedicated backend regression for this calculation was not found, so this is implemented but not verified to the same standard as customer advances.
- **Expense**: a recorded cost such as electricity or delivery. The current expense model stores amount, date and description but not a paid/unpaid state or supplier relationship.
- **Receivable**: amount still due to this business on active sales after active receipt allocations.
- **Payable**: amount this business still owes on active purchases/expense obligations supported by the backend model. Current dashboard supplier payables are computed from active purchases after supplier-payment allocations; unpaid expenses are not included.

## Simple examples

### Sell ₹5,000; receive ₹2,000 against that sale

Record a ₹5,000 SALE. Record a separate ₹2,000 CUSTOMER_RECEIPT, then allocate it to the sale. Active receivable = ₹5,000 - ₹2,000 = ₹3,000. The receipt does not add ₹2,000 to sales.

### Receipt corrected from ₹2,000 to ₹1,500

Use a payment correction proposal with a reason. The original receipt remains in history/reversal linkage; a replacement receipt is created atomically. If its allocation is preserved/rebuilt as the correction workflow specifies, receivable becomes ₹3,500. Always inspect the proposed allocation relationships before approval.

### Fully paid sale ₹5,000; receipt corrected from ₹5,000 to ₹4,000

With the receipt allocated, receivable is zero. After a correction to ₹4,000, the active allocation can cover at most ₹4,000; remaining receivable is ₹1,000. A payment larger than the open bill cannot be allocated beyond the bill amount.

### Customer advance or unallocated receipt

Record the money as CUSTOMER_RECEIPT and choose `ADVANCE` or `UNALLOCATED` in review. Neither creates a sale. Neither is counted as customer receivable. A later sale/allocation is a separate action.

### Supplier bill ₹4,000; payment ₹1,500

Record PURCHASE ₹4,000. Record SUPPLIER_PAYMENT ₹1,500 and allocate to that purchase. Payable = ₹2,500. Correcting the payment to ₹1,000 means payable = ₹3,000 if the allocation is adjusted accordingly.

### Unpaid expense ₹350

Record EXPENSE ₹350 with its description. The dashboard expense total increases by ₹350. The current database has no expense paid/unpaid state and no payable link, so it cannot reliably represent an unpaid expense as a payable. Business Assistant explicitly returns clarification for an unpaid-expense question.

### Supplier payment without a purchase

A SUPPLIER_PAYMENT may be recorded without a purchase; it does not independently create supplier debt. Review can classify its remainder as ADVANCE or UNALLOCATED. ADVANCE contributes to the supplier-advances dashboard value; UNALLOCATED remains separately classified. The supplier-advance calculation lacks dedicated backend regression coverage, so verify the exact screen totals manually before relying on it.

## Active totals and reversals

Dashboard and backend calculations use integer paise. Active transaction totals exclude reversed records. Customer receivables are active SALE totals less active allocation events; supplier payables are active PURCHASE totals less active supplier-payment allocations. Reversal records preserve the original and reason, and reverse relevant stock effects. Payment allocations/release events are append-only; the current net allocation is calculated from those events.

Gross sales are not collections. Collections are receipts. Revenue is not profit. ORBIT does not calculate profit because the application does not model cost of goods sold/margins reliably. Dashboard expenses are expense records, not necessarily cash-paid expenses.

## Safe correction and reversal

Use History (transactions) or Payments (payment records), choose the proposed action, provide a reason, review the replacement and linked allocations, and approve with current versions. If another change makes the target stale, the action must be proposed again. A cancelled draft is only an unconfirmed draft; it does not erase a confirmed financial event. Nothing in this guide authorizes hard deletion.

## Not represented completely

- Expense settlement/payment tracking and expense payables.
- A distinct supplier-advance ledger.
- Bank reconciliation, GST/tax filing, profit statements, inventory valuation, credit notes, compound/multi-line invoicing, or full accounting standards.
- Automatic allocation from arbitrary natural-language commands.

For tested phrase examples, see the [voice command catalogue](ORBIT_VOICE_COMMAND_CATALOGUE.md). For query calculations and source records, see the [Business Assistant guide](ORBIT_BUSINESS_ASSISTANT_GUIDE.md).
