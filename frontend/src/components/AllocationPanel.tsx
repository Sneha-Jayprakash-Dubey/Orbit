import { useState } from "react";
import type { Payment, Transaction } from "../types";
import { formatScaledInteger, parseScaledInteger } from "../utils/exactDecimal";

interface Props {
  payment: Payment;
  transactions: Transaction[];
  busy: boolean;
  onAllocate: (allocations: Array<{ transaction_id: string; amount_paise: number }>) => Promise<void>;
  onRelease: (allocationEventId: string, transactionId: string) => Promise<void>;
  onClose: () => void;
}

export default function AllocationPanel({
  payment,
  transactions,
  busy,
  onAllocate,
  onRelease,
  onClose,
}: Props) {
  const [amounts, setAmounts] = useState<Record<string, string>>({});
  const [validationError, setValidationError] = useState("");
  const partyId = payment.customer_id ?? payment.supplier_id;
  const expectedType = payment.type === "CUSTOMER_RECEIPT" ? "SALE" : "PURCHASE";
  const eligible = transactions.filter((transaction) =>
    transaction.type === expectedType
    && (transaction.customer_id ?? transaction.supplier_id) === partyId
    && !transaction.reversed
    && transaction.outstanding_paise > 0,
  );

  function submit() {
    const entered = Object.entries(amounts).filter(([, value]) => value.trim() !== "");
    if (entered.length === 0) {
      setValidationError("Enter at least one positive allocation amount.");
      return;
    }
    const allocations = [];
    for (const [transaction_id, value] of entered) {
      const amount_paise = parseScaledInteger(value, 2);
      if (amount_paise == null) {
        setValidationError("Enter positive amounts with no more than two decimal places.");
        return;
      }
      allocations.push({ transaction_id, amount_paise });
    }
    setValidationError("");
    void onAllocate(allocations);
  }

  return (
    <section className="card allocation-panel" aria-label="Payment allocation proposal">
      <div className="section-title-row">
        <h2>Allocate payment remainder</h2>
        <button className="button text-button" onClick={onClose}>Close</button>
      </div>
      <p>Remaining: ₹{formatScaledInteger(payment.unallocated_paise, 2)}. Choose existing eligible records. Approval is separate.</p>
      {eligible.length === 0 ? (
        <p className="empty-state">No eligible outstanding transactions for this party.</p>
      ) : (
        <div className="allocation-options">
          {eligible.map((transaction) => (
            <label key={transaction.id} className="allocation-option">
              <span>
                {transaction.type} · {transaction.business_date}
                <small>Outstanding ₹{formatScaledInteger(transaction.outstanding_paise, 2)}</small>
              </span>
              <input
                type="number"
                min="0.01"
                step="0.01"
                aria-label={`Amount to allocate to ${transaction.id}`}
                placeholder="₹ amount"
                value={amounts[transaction.id] ?? ""}
                aria-invalid={Boolean(validationError)}
                onChange={(event) => {
                  setAmounts((current) => ({ ...current, [transaction.id]: event.target.value }));
                  setValidationError("");
                }}
              />
            </label>
          ))}
        </div>
      )}
      {payment.allocations?.map((allocation) => (
        <div className="allocation-option" key={allocation.allocation_event_id}>
          <span>
            Active allocation · {allocation.transaction_id}
            <small>₹{formatScaledInteger(allocation.amount_paise, 2)}</small>
          </span>
          <button
            className="button secondary"
            disabled={busy}
            onClick={() => void onRelease(allocation.allocation_event_id, allocation.transaction_id)}
          >
            Propose release
          </button>
        </div>
      ))}
      {validationError && <p className="validation-note" role="alert">{validationError}</p>}
      <div className="review-actions">
        <button className="button primary" disabled={busy || eligible.length === 0} onClick={submit}>
          Propose allocation
        </button>
      </div>
    </section>
  );
}
