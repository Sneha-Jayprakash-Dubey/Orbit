import { useMemo, useState } from "react";
import type { Entity, Payment, Product, ProposedAction, Transaction } from "../types";
import {
  calculateLineTotalPaise,
  formatRupees,
  formatScaledInteger,
  parseScaledInteger,
} from "../utils/exactDecimal";

interface Props {
  transactions: Transaction[];
  payments?: Payment[];
  products: Product[];
  customers: Entity[];
  suppliers: Entity[];
  busy: boolean;
  onPropose: (action: ProposedAction, beforeSummary: string) => void;
}

export default function TransactionHistory({ transactions, payments = [], products, customers, suppliers, busy, onPropose }: Props) {
  const [editing, setEditing] = useState<Transaction | null>(null);
  const [amount, setAmount] = useState("");
  const [date, setDate] = useState("");
  const [quantity, setQuantity] = useState("");
  const [unitPrice, setUnitPrice] = useState("");
  const [reason, setReason] = useState("");
  const [reversing, setReversing] = useState<Transaction | null>(null);
  const [validationError, setValidationError] = useState("");
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("ALL");
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [editingPayment, setEditingPayment] = useState<Payment | null>(null);

  const filteredTransactions = useMemo(() => {
    const term = search.trim().toLocaleLowerCase();
    return transactions.filter((record) => {
      if (typeFilter !== "ALL" && record.type !== typeFilter) return false;
      if (fromDate && record.business_date < fromDate) return false;
      if (toDate && record.business_date > toDate) return false;
      if (!term) return true;
      const customer = customers.find((item) => item.id === record.customer_id)?.name ?? "";
      const supplier = suppliers.find((item) => item.id === record.supplier_id)?.name ?? "";
      const productNames = (record.items ?? []).map((item) =>
        products.find((product) => product.id === item.product_id)?.name ?? "",
      );
      const searchable = [record.type, record.business_date, record.description ?? "", customer,
        supplier, ...productNames, formatRupees(record.total_paise)].join(" ").toLocaleLowerCase();
      return searchable.includes(term);
    });
  }, [transactions, products, customers, suppliers, search, typeFilter, fromDate, toDate]);

  function beginEdit(record: Transaction) {
    setEditing(record);
    setAmount(formatScaledInteger(record.total_paise, 2));
    setDate(record.business_date);
    setReason("");
    setValidationError("");
    const item = record.items?.[0];
    setQuantity(item ? formatScaledInteger(item.quantity_milli, 3) : "");
    setUnitPrice(item?.unit_price_paise != null ? formatScaledInteger(item.unit_price_paise, 2) : "");
  }

  async function submitCorrection() {
    if (!editing || !date || !reason.trim()) return;
    const item = editing.items?.[0];
    let amountPaise: number | undefined;
    if (!item) {
      const parsedAmount = parseScaledInteger(amount, 2);
      if (parsedAmount == null) {
        setValidationError("Enter a positive amount with no more than two decimal places.");
        return;
      }
      amountPaise = parsedAmount;
    }
    let itemValues: {
      quantityMilli: number;
      unitPricePaise: number | null;
      lineTotalPaise: number;
    } | undefined;
    if (item) {
      const quantityMilli = parseScaledInteger(quantity, 3);
      const unitPricePaise = item.unit_price_paise == null ? null : parseScaledInteger(unitPrice, 2);
      if (quantityMilli == null || (item.unit_price_paise != null && unitPricePaise == null)) {
        setValidationError("Enter a positive quantity and a valid unit price when one was stated on the original record.");
        return;
      }
      const lineTotalPaise = unitPricePaise == null
        ? item.line_total_paise
        : calculateLineTotalPaise(quantityMilli, unitPricePaise);
      if (lineTotalPaise == null) {
        setValidationError("The calculated item total is outside the supported range.");
        return;
      }
      itemValues = { quantityMilli, unitPricePaise, lineTotalPaise };
    }
    setValidationError("");
    if (editing.type === "EXPENSE" && amountPaise == null) {
      setValidationError("Enter a positive amount with no more than two decimal places.");
      return;
    }
    const replacement: Record<string, unknown> = {
      type: editing.type,
      business_date: date,
      ...(editing.customer_id ? { customer_id: editing.customer_id } : {}),
      ...(editing.supplier_id ? { supplier_id: editing.supplier_id } : {}),
      ...(editing.type === "EXPENSE" ? {
        amount_paise: amountPaise,
        description: editing.description,
      } : {}),
    };
    if (item && itemValues) {
      replacement.items = [{
        product_id: item.product_id,
        quantity_milli: itemValues.quantityMilli,
        unit_price_paise: itemValues.unitPricePaise,
        line_total_paise: itemValues.lineTotalPaise,
      }];
      replacement.total_paise = itemValues.lineTotalPaise;
    } else if (editing.type !== "EXPENSE") {
      if (amountPaise == null) {
        setValidationError("Enter a positive amount with no more than two decimal places.");
        return;
      }
      replacement.total_paise = amountPaise;
    }
    try {
      const response = await fetch("/api/actions/propose", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          kind: "CORRECT_TRANSACTION",
          transaction_id: editing.id,
          reason: reason.trim(),
          replacement,
          target_versions: { [editing.id]: editing.version },
        }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.error?.message ?? "Could not propose correction.");
      onPropose(body, `${editing.type} · ${money(editing.total_paise)} · ${editing.business_date}`);
      setEditing(null);
    } catch (error) {
      window.dispatchEvent(new CustomEvent("orbit-error", {
        detail: error instanceof Error ? error.message : "Could not propose correction.",
      }));
    }
  }

  async function proposeReversal(record: Transaction) {
    const response = await fetch("/api/actions/propose", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        kind: "REVERSE_TRANSACTION",
        transaction_id: record.id,
        reason: reason.trim() || "User-requested reversal",
        target_versions: { [record.id]: record.version },
      }),
    });
    const body = await response.json();
    if (!response.ok) {
      window.dispatchEvent(new CustomEvent("orbit-error", {
        detail: body.error?.message ?? "Could not propose reversal.",
      }));
      return;
    }
    onPropose(body, `${record.type} · ${money(record.total_paise)} · ${record.business_date}`);
    setReversing(null);
    setReason("");
  }

  async function proposePaymentCorrection() {
    if (!editingPayment || !reason.trim()) return;
    const amountPaise = parseScaledInteger(amount, 2);
    if (amountPaise == null) {
      setValidationError("Enter a positive amount with no more than two decimal places.");
      return;
    }
    const targetVersions: Record<string, number> = { [editingPayment.id]: editingPayment.version };
    for (const allocation of editingPayment.allocations ?? []) {
      const transaction = transactions.find((item) => item.id === allocation.transaction_id);
      const version = allocation.transaction_version ?? transaction?.version;
      if (version != null) targetVersions[allocation.transaction_id] = version;
    }
    try {
      const response = await fetch("/api/actions/propose", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          kind: "CORRECT_PAYMENT", payment_id: editingPayment.id, reason: reason.trim(),
          target_versions: targetVersions,
          replacement: {
            amount_paise: amountPaise, business_date: date,
            unallocated_classification: editingPayment.unallocated_classification,
          },
        }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.error?.message ?? "Could not propose payment correction.");
      onPropose(body, `${editingPayment.type} · ${money(editingPayment.amount_paise)} · ${editingPayment.business_date}`);
      setEditingPayment(null);
    } catch (error) {
      window.dispatchEvent(new CustomEvent("orbit-error", { detail: error instanceof Error ? error.message : "Could not propose payment correction." }));
    }
  }

  return (
    <section className="page-card">
      <div className="surface-heading">
        <div>
          <p className="eyebrow">LEDGER HISTORY</p>
          <h2>Transactions</h2>
          <p>Corrections and reversals are proposals; saved records are never directly edited.</p>
        </div>
        <span className="record-count">{filteredTransactions.length} of {transactions.length} records</span>
      </div>
      <div className="history-filters" role="search" aria-label="Filter transactions">
        <label>Search records
          <input type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Customer, product, description, amount" />
        </label>
        <label>Type
          <select value={typeFilter} onChange={(event) => setTypeFilter(event.target.value)}>
            <option value="ALL">All types</option>
            <option value="SALE">Sales</option>
            <option value="PURCHASE">Purchases</option>
            <option value="EXPENSE">Expenses</option>
          </select>
        </label>
        <label>From date<input type="date" value={fromDate} max={toDate || undefined} onChange={(event) => setFromDate(event.target.value)} /></label>
        <label>To date<input type="date" value={toDate} min={fromDate || undefined} onChange={(event) => setToDate(event.target.value)} /></label>
      </div>
      {payments.length > 0 && <div className="transaction-history payment-history">
        <h3>Receipts and supplier payments</h3>
        {payments.map((payment) => <article className="transaction-row" key={payment.id}>
          <div>
            <strong>{payment.type}</strong>
            <small>{payment.business_date} · {money(payment.amount_paise)} · {money(payment.allocated_paise)} allocated</small>
            {payment.customer_id && <small>{customers.find((item) => item.id === payment.customer_id)?.name ?? "Customer unavailable"}</small>}
            {payment.supplier_id && <small>{suppliers.find((item) => item.id === payment.supplier_id)?.name ?? "Supplier unavailable"}</small>}
            <small>{payment.reversed ? "Reversed" : `${money(payment.unallocated_paise)} unallocated`}</small>
          </div>
          {!payment.reversed && <button className="button secondary" disabled={busy} onClick={() => {
            setEditingPayment(payment); setAmount(formatScaledInteger(payment.amount_paise, 2));
            setDate(payment.business_date); setReason(""); setValidationError("");
          }}>Propose correction</button>}
          {editingPayment?.id === payment.id && <div className="inline-form correction-form">
            <label>Replacement amount (₹)<input type="number" min="0.01" step="0.01" value={amount} onChange={(event) => { setAmount(event.target.value); setValidationError(""); }} /></label>
            <label>Business date<input type="date" value={date} onChange={(event) => setDate(event.target.value)} /></label>
            <label>Correction reason<input value={reason} onChange={(event) => setReason(event.target.value)} /></label>
            {validationError && <p className="validation-note" role="alert">{validationError}</p>}
            <button className="button primary" disabled={busy || !reason.trim()} onClick={() => void proposePaymentCorrection()}>Create correction proposal</button>
            <button className="button text-button" onClick={() => setEditingPayment(null)}>Cancel</button>
          </div>}
        </article>)}
      </div>}
      <div className="transaction-history">
        {filteredTransactions.map((record) => (
          <article className="transaction-row" key={record.id}>
            <div>
              <strong>{record.type}</strong>
              <small>{record.business_date} · {money(record.total_paise)}</small>
              {record.customer_id && <small>{customers.find((item) => item.id === record.customer_id)?.name ?? "Customer unavailable"}</small>}
              {record.supplier_id && <small>{suppliers.find((item) => item.id === record.supplier_id)?.name ?? "Supplier unavailable"}</small>}
              {record.type === "SALE" && !record.customer_id && <small>Walk-in sale</small>}
              {record.description && <small>{record.description}</small>}
              {record.items?.map((item) => {
                const product = products.find((entry) => entry.id === item.product_id);
                return <small key={item.id}>{product?.name ?? "Product unavailable"} · {formatScaledInteger(item.quantity_milli, 3)} {product?.unit_label ?? "units"} · {money(item.line_total_paise)}</small>;
              })}
              <small>{record.reversed ? "Reversed" : `${money(record.allocated_paise)} allocated`}</small>
            </div>
            {!record.reversed && (
              <div className="transaction-actions">
                <button
                  className="button secondary"
                  disabled={busy || record.allocated_paise > 0}
                  title={record.allocated_paise > 0 ? "Release allocations first" : undefined}
                  onClick={() => beginEdit(record)}
                >Propose correction</button>
                <button
                  className="button text-button"
                  disabled={busy || record.allocated_paise > 0}
                  title={record.allocated_paise > 0 ? "Release allocations first" : undefined}
                  onClick={() => { setReversing(record); setReason(""); }}
                >Propose reversal</button>
              </div>
            )}
            {reversing?.id === record.id && (
              <div className="inline-form">
                <label>Reason for reversal<input value={reason} onChange={(event) => setReason(event.target.value)} /></label>
                <button className="button secondary" disabled={busy} onClick={() => void proposeReversal(record)}>Create proposal</button>
                <button className="button text-button" onClick={() => setReversing(null)}>Cancel</button>
              </div>
            )}
            {editing?.id === record.id && (
              <div className="inline-form correction-form">
                <p>Current value: <strong>{money(record.total_paise)}</strong></p>
                {record.items?.[0] ? (
                  <>
                    <p>Product: {products.find((product) => product.id === record.items?.[0].product_id)?.name ?? "Product"}</p>
                    <label>Quantity<input type="number" min="0.001" step="0.001" value={quantity} onChange={(event) => { setQuantity(event.target.value); setValidationError(""); }} /></label>
                    {record.items[0].unit_price_paise != null
                      ? <label>Unit price (₹)<input type="number" min="0.01" step="0.01" value={unitPrice} onChange={(event) => { setUnitPrice(event.target.value); setValidationError(""); }} /></label>
                      : <small>The original sale had no stated unit price; its explicit line total is retained.</small>}
                  </>
                ) : (
                  <label>Replacement amount (₹)<input type="number" min="0.01" step="0.01" value={amount} onChange={(event) => { setAmount(event.target.value); setValidationError(""); }} /></label>
                )}
                <label>Business date<input type="date" value={date} onChange={(event) => setDate(event.target.value)} /></label>
                <label>Correction reason<input value={reason} onChange={(event) => setReason(event.target.value)} /></label>
                {validationError && <p className="validation-note" role="alert">{validationError}</p>}
                <button className="button primary" disabled={busy || !reason.trim()} onClick={() => void submitCorrection()}>Create correction proposal</button>
                <button className="button text-button" onClick={() => setEditing(null)}>Cancel</button>
              </div>
            )}
          </article>
        ))}
        {filteredTransactions.length === 0 && <p className="empty-state">{transactions.length === 0 ? "No transactions recorded yet." : "No transactions match these filters."}</p>}
      </div>
    </section>
  );
}

function money(paise: number) {
  return formatRupees(paise);
}
