import { useEffect, useState } from "react";
import { api } from "../services/apiClient";
import type { Entity, LedgerRecord } from "../types";
import { formatRupees } from "../utils/exactDecimal";

export default function LedgerRegister({ customers, suppliers }: { customers: Entity[]; suppliers: Entity[] }) {
  const [rows, setRows] = useState<LedgerRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [filters, setFilters] = useState({ from_date: "", to_date: "", type: "", customer_id: "", supplier_id: "", status: "", min_paise: "", max_paise: "", q: "" });
  const [offset, setOffset] = useState(0);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    const timer = window.setTimeout(() => {
      void api.ledger({ ...filters, offset }).then((result) => {
        if (active) { setRows(result.items); setTotal(result.total); setError(""); }
      }).catch((cause: unknown) => { if (active) setError(cause instanceof Error ? cause.message : "Ledger could not be loaded."); });
    }, 150);
    return () => { active = false; window.clearTimeout(timer); };
  }, [filters, offset]);
  function update(name: keyof typeof filters, value: string) { setFilters((old) => ({ ...old, [name]: value })); setOffset(0); }
  const partyName = (row: LedgerRecord) => row.customer_id
    ? customers.find((party) => party.id === row.customer_id)?.name ?? "Customer unavailable"
    : row.supplier_id ? suppliers.find((party) => party.id === row.supplier_id)?.name ?? "Supplier unavailable" : "—";
  return <section className="page-card">
    <div className="surface-heading"><div><p className="eyebrow">PERSISTED BUSINESS RECORDS</p><h2>Transactions</h2><p>Sales, purchases, expenses, receipts and supplier payments from your business records.</p></div><span className="record-count">{total} records</span></div>
    <div className="history-filters" role="search" aria-label="Filter transaction register">
      <label>Search<input type="search" value={filters.q} onChange={(e) => update("q", e.target.value)} placeholder="Party, product, note or reference" /></label>
      <label>Type<select value={filters.type} onChange={(e) => update("type", e.target.value)}><option value="">All activity</option><option>SALE</option><option>PURCHASE</option><option>EXPENSE</option><option>CUSTOMER_RECEIPT</option><option>SUPPLIER_PAYMENT</option></select></label>
      <label>Customer<select value={filters.customer_id} onChange={(e) => update("customer_id", e.target.value)}><option value="">All customers</option>{customers.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
      <label>Supplier<select value={filters.supplier_id} onChange={(e) => update("supplier_id", e.target.value)}><option value="">All suppliers</option>{suppliers.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
      <label>Status<select value={filters.status} onChange={(e) => update("status", e.target.value)}><option value="">All statuses</option>{["PAID", "PARTIALLY_PAID", "UNPAID", "OVERDUE", "ADVANCE", "UNALLOCATED"].map((x) => <option key={x}>{x}</option>)}</select></label>
      <label>From<input type="date" value={filters.from_date} onChange={(e) => update("from_date", e.target.value)} /></label><label>To<input type="date" value={filters.to_date} onChange={(e) => update("to_date", e.target.value)} /></label>
      <label>Minimum ₹<input type="number" min="0" step="0.01" value={filters.min_paise ? Number(filters.min_paise) / 100 : ""} onChange={(e) => update("min_paise", e.target.value === "" ? "" : String(Math.round(Number(e.target.value) * 100)))} /></label><label>Maximum ₹<input type="number" min="0" step="0.01" value={filters.max_paise ? Number(filters.max_paise) / 100 : ""} onChange={(e) => update("max_paise", e.target.value === "" ? "" : String(Math.round(Number(e.target.value) * 100)))} /></label>
    </div>
    {error && <p role="alert" className="error-banner">{error}</p>}
    <div className="transaction-history" role="list" aria-label="Filtered transactions">
      {rows.map((row) => <article className="transaction-row" role="listitem" key={`${row.record_kind}:${row.id}`}>
        <div><strong>{row.type.replaceAll("_", " ")}</strong><small>{row.business_date} · {partyName(row)} · Ref {row.reference.slice(0, 8)}</small>{row.description && <small>{row.description}</small>}<small>Status: {row.reversed ? "REVERSED" : row.payment_status}</small></div>
        <div className="ledger-values"><span>Amount <strong>{formatRupees(row.amount_paise)}</strong></span><span>Outstanding <strong>{formatRupees(row.outstanding_paise)}</strong></span></div>
      </article>)}
      {rows.length === 0 && !error && <p className="empty-state">No saved records match these filters.</p>}
    </div>
    <div className="ledger-pagination"><button className="button secondary" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 100))}>Previous</button><span>{total === 0 ? 0 : offset + 1}–{Math.min(offset + rows.length, total)} of {total}</span><button className="button secondary" disabled={offset + rows.length >= total} onClick={() => setOffset(offset + 100)}>Next</button></div>
  </section>;
}
