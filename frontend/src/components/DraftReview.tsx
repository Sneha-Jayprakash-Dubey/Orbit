import { useEffect, useState } from "react";
import type { Draft, DraftFields, Entity, Product } from "../types";
import { buildDraftSummary, voiceText } from "../services/voiceCopy";
import {
  calculateLineTotalPaise,
  formatRupees,
  formatScaledInteger,
  parseScaledInteger,
} from "../utils/exactDecimal";

interface Props {
  draft: Draft;
  customers: Entity[];
  suppliers: Entity[];
  products: Product[];
  busy: boolean;
  onSave: (fields: DraftFields) => Promise<void>;
  onConfirm: () => Promise<void>;
  onCancel: () => Promise<void>;
  language?: string;
}

const rupees = (paise?: number | null) => (paise == null ? "" : formatScaledInteger(paise, 2));
const money = (paise?: number) => (paise == null
  ? "Add amount"
  : formatRupees(paise));
const displayQuantity = (milli?: number) => (milli == null ? "" : formatScaledInteger(milli, 3));

export default function DraftReview({
  draft,
  customers,
  suppliers,
  products,
  busy,
  onSave,
  onConfirm,
  onCancel,
  language = "en",
}: Props) {
  const [fields, setFields] = useState<DraftFields>(draft.fields);
  const [rawInputs, setRawInputs] = useState<Record<string, string>>({});
  const [inputErrors, setInputErrors] = useState<Record<string, string>>({});
  const isSale = draft.intent === "SALE";
  const isPurchase = draft.intent === "PURCHASE";
  const isExpense = draft.intent === "EXPENSE";
  const isReceipt = draft.intent === "CUSTOMER_RECEIPT";
  const isSupplierPayment = draft.intent === "SUPPLIER_PAYMENT";
  const isPayment = isReceipt || isSupplierPayment;
  const partyOptions = isSale || isReceipt ? customers : suppliers;
  const partyKey = isSale || isReceipt ? "customer_id" : "supplier_id";
  const item = fields.items?.[0];
  const product = item && products.find((candidate) => candidate.id === item.product_id);
  const itemTotal = item?.line_total_paise;
  const amountValue = isSale || isPurchase
    ? fields.total_paise ?? fields.amount_paise
    : fields.amount_paise;
  const missing = draft.missing_fields;
  const hasUnsavedChanges = JSON.stringify(fields) !== JSON.stringify(draft.fields);
  const counterparty = fields[partyKey as "customer_id" | "supplier_id"];
  const counterpartyName = partyOptions.find((option) => option.id === counterparty)?.name
    ?? fields.proposed_customer?.name ?? fields.proposed_supplier?.name
    ?? fields.counterparty_candidate?.name;

  useEffect(() => {
    setFields(draft.fields);
    setRawInputs({});
    setInputErrors({});
  }, [draft.id, draft.version, draft.payload_hash]);

  function updateInput(key: string, value: string, error: string | null) {
    setRawInputs((current) => ({ ...current, [key]: value }));
    setInputErrors((current) => {
      const next = { ...current };
      if (error) next[key] = error;
      else delete next[key];
      return next;
    });
  }

  function setAmount(value: string) {
    const paise = parseScaledInteger(value, 2);
    if (paise == null) {
      updateInput("amount", value, "Enter a positive amount with no more than two decimal places.");
      return;
    }
    updateInput("amount", value, null);
    setFields((current) => {
      const previousTotal = current.total_paise ?? current.amount_paise;
      const saleWasFullyPaid = current.sale_payment_confirmed === true
        && current.payment_received_paise != null
        && current.payment_received_paise === previousTotal;
      const purchaseWasFullyPaid = current.purchase_payment_confirmed === true
        && current.payment_made_paise != null
        && current.payment_made_paise === previousTotal;
      return {
        ...current,
        amount_paise: paise,
        total_paise: paise,
        payment_received_paise: saleWasFullyPaid ? paise : current.payment_received_paise,
        payment_made_paise: purchaseWasFullyPaid ? paise : current.payment_made_paise,
        proposed_product: current.proposed_product?.quantity_milli != null
          ? { ...current.proposed_product, line_total_paise: paise }
          : current.proposed_product,
      };
    });
  }

  function setFollowupPayment(key: "payment_received_paise" | "payment_made_paise", value: string) {
    const paise = parseScaledInteger(value, 2);
    const total = fields.total_paise ?? fields.amount_paise;
    const error = paise == null || paise <= 0
      ? "Enter an amount above zero. Choose ‘not yet’ if no money was paid."
      : total != null && paise > total ? "The amount paid cannot be more than the transaction total." : null;
    updateInput(key, value, error);
    if (paise == null || paise <= 0 || error) return;
    setFields((current) => ({
      ...current,
      sale_payment_confirmed: key === "payment_received_paise" ? true : current.sale_payment_confirmed,
      purchase_payment_confirmed: key === "payment_made_paise" ? true : current.purchase_payment_confirmed,
      [key]: paise,
    }));
  }

  function setItemField(key: "quantity_milli" | "unit_price_paise", value: string) {
    if (!item) return;
    const inputKey = key === "quantity_milli" ? "quantity" : "unitPrice";
    const parsed = parseScaledInteger(value, key === "quantity_milli" ? 3 : 2);
    if (parsed == null) {
      updateInput(
        inputKey,
        value,
        key === "quantity_milli"
          ? "Enter a positive quantity with no more than three decimal places."
          : "Enter a positive unit price with no more than two decimal places.",
      );
      return;
    }
    const next = {
      ...item,
      [key]: parsed,
    };
    if (key === "quantity_milli" && item.unit_price_paise == null) {
      setFields((current) => ({ ...current, items: [next] }));
      updateInput(inputKey, value, null);
      return;
    }
    if (next.unit_price_paise == null) return;
    const lineTotal = calculateLineTotalPaise(next.quantity_milli, next.unit_price_paise);
    if (lineTotal == null) {
      updateInput(inputKey, value, "The calculated item total is outside the supported range.");
      return;
    }
    updateInput(inputKey, value, null);
    next.line_total_paise = lineTotal;
    setFields((current) => ({ ...current, total_paise: next.line_total_paise, items: [next] }));
  }

  return (
    <section className="card draft-card" aria-labelledby="draft-title">
      <div className="draft-header">
        <div className="draft-title">
          <p className="eyebrow">REVIEW BEFORE SAVING</p>
          <h2 id="draft-title">{{
            SALE: language === "hi" ? "सामान बेचा" : language === "gu" ? "સામાન વેચ્યો" : "Goods sold",
            PURCHASE: language === "hi" ? "सामान खरीदा" : language === "gu" ? "સામાન ખરીદ્યો" : "Goods bought",
            EXPENSE: language === "hi" ? "दुकान का खर्च" : language === "gu" ? "દુકાનનો ખર્ચ" : "Shop expense",
            CUSTOMER_RECEIPT: language === "hi" ? "पैसे आए" : language === "gu" ? "પૈસા આવ્યા" : "Money came in",
            SUPPLIER_PAYMENT: language === "hi" ? "पैसे दिए" : language === "gu" ? "પૈસા આપ્યા" : "Money paid out",
          }[draft.intent]}</h2>
        </div>
        <span className={`status-pill ${draft.status.toLowerCase()}`}>{draft.status}</span>
      </div>
      {fields.source_transcript && (
        <details className="draft-source">
          <summary>Voice source · {fields.source_language ?? "unknown"} ({fields.recognition_locale ?? "locale unavailable"})</summary>
          <p>{fields.source_transcript}</p>
        </details>
      )}
      <div className="draft-summary">
        <div className="draft-total">
          <span>TRANSACTION TOTAL</span>
          <strong>{money(itemTotal ?? amountValue)}</strong>
        </div>
        <div className="draft-facts">
          <div>
            <span>COUNTERPARTY</span>
            <strong>{counterpartyName ?? (isExpense ? "Not applicable" : "Choose below")}</strong>
          </div>
          <div>
            <span>BUSINESS DATE</span>
            <strong>{fields.business_date || "Choose below"}</strong>
          </div>
          <div className="draft-fact-detail">
            <span>{item ? "ITEM" : isExpense ? "DESCRIPTION" : isPayment ? "REMAINDER" : "DETAILS"}</span>
            <strong>
              {item
                ? `${displayQuantity(item.quantity_milli)} ${product?.unit_label ?? "unit"} ${product?.name ?? "product"} · ${item.unit_price_paise == null ? "unit price not stated" : `${money(item.unit_price_paise)} each`}`
                : fields.proposed_product?.quantity_milli != null
                  ? `${displayQuantity(fields.proposed_product.quantity_milli)} ${fields.proposed_product.unit_label} ${fields.proposed_product.name} · unit price not stated`
                  : fields.description || fields.unallocated_classification || "No additional details"}
            </strong>
          </div>
        </div>
      </div>
      <p className="draft-spoken-summary" lang={`${language}-IN`} aria-label="Transaction summary">
        {buildDraftSummary(language, draft, customers, suppliers, products)}
      </p>

      <div className="draft-edit-heading">
        <div>
          <h3>Check the details</h3>
          <p>Make any changes, then save them before confirming.</p>
        </div>
        {hasUnsavedChanges && <span className="unsaved-tag">Unsaved edits</span>}
      </div>
      <div className="draft-fields">
        {fields.counterparty_candidate && !fields.customer_id && !fields.supplier_id && (
          <p className="validation-note" role="status">
            Heard “{fields.counterparty_candidate.name}”. {fields.counterparty_candidate.matches.length > 0
              ? `Possible matches: ${fields.counterparty_candidate.matches.map((match) => match.name).join(", ")}. Select the intended ${fields.counterparty_candidate.entity_type.toLowerCase()} below.`
              : `No match was found. Review the proposed ${fields.counterparty_candidate.entity_type.toLowerCase()} below before confirming.`}
          </p>
        )}
        {fields.proposed_customer && (
          <div className="proposed-entity" aria-label="Proposed new customer">
            <span>New customer proposed</span>
            <label>
              Customer name
              <input
                value={fields.proposed_customer.name}
                onChange={(event) => setFields((current) => ({
                  ...current,
                  proposed_customer: { name: event.target.value },
                  customer_id: undefined,
                }))}
              />
            </label>
          </div>
        )}
        {fields.proposed_supplier && (
          <div className="proposed-entity" aria-label="Proposed new supplier">
            <span>New supplier proposed</span>
            <label>
              Supplier name
              <input
                value={fields.proposed_supplier.name}
                onChange={(event) => setFields((current) => ({
                  ...current,
                  proposed_supplier: { name: event.target.value },
                  supplier_id: undefined,
                }))}
              />
            </label>
          </div>
        )}
        {fields.proposed_product && (
          <div className="proposed-entity" aria-label="Proposed new product or service">
            <span>New product or service proposed</span>
            <label>
              Name
              <input
                value={fields.proposed_product.name}
                onChange={(event) => setFields((current) => ({
                  ...current,
                  proposed_product: { ...current.proposed_product!, name: event.target.value },
                }))}
              />
            </label>
            <label>
              Unit of measurement
              <input
                value={fields.proposed_product.unit_label}
                onChange={(event) => setFields((current) => ({
                  ...current,
                  proposed_product: { ...current.proposed_product!, unit_label: event.target.value },
                }))}
              />
            </label>
            {fields.proposed_product.quantity_milli != null && (
              <>
                <label>
                  Quantity
                  <input
                    type="number"
                    min="0.001"
                    step="0.001"
                    value={displayQuantity(fields.proposed_product.quantity_milli)}
                    onChange={(event) => {
                      const quantity = parseScaledInteger(event.target.value, 3);
                      if (quantity != null) setFields((current) => ({
                        ...current,
                        proposed_product: {
                          ...current.proposed_product!,
                          quantity_milli: quantity,
                        },
                      }));
                    }}
                  />
                </label>
                <p>Stated item total: <strong>{money(fields.proposed_product.line_total_paise)}</strong>. Unit price was not stated and has not been inferred.</p>
              </>
            )}
          </div>
        )}
        {isPurchase && !fields.supplier_id && (
          <p className="validation-note" role="status">
            Choose the supplier for this purchase below. If this supplier is not listed, add it under Entities, then return to this draft. ORBIT will not save the purchase until you confirm the reviewed details.
          </p>
        )}
        {(isSale || isReceipt || isPurchase || draft.intent === "SUPPLIER_PAYMENT") && (
          <label>
            {isSale || isReceipt ? "Customer" : "Supplier"}
            <select
              value={(fields as Record<string, string | undefined>)[partyKey] ?? ""}
              onChange={(event) => setFields((current) => {
                const next = { ...current, [partyKey]: event.target.value || undefined };
                if (isSale || isReceipt) delete next.proposed_customer;
                else delete next.proposed_supplier;
                return next;
              })}
            >
              <option value="">Select an existing record</option>
              {partyOptions.map((option) => <option key={option.id} value={option.id}>{option.name}</option>)}
            </select>
          </label>
        )}
        {item && (
          <div className="item-review">
            <span>
              Product: {product?.name ?? "Unknown"} · {product?.unit_label ?? "unit"}
            </span>
            {item.unit_price_paise != null && <label>
              Quantity
              <input
                type="number"
                min="0.001"
                step="0.001"
                value={rawInputs.quantity ?? displayQuantity(item.quantity_milli)}
                aria-invalid={Boolean(inputErrors.quantity)}
                aria-describedby={inputErrors.quantity ? "quantity-error" : undefined}
                onChange={(event) => setItemField("quantity_milli", event.target.value)}
              />
              {inputErrors.quantity && <span id="quantity-error" className="validation-note">{inputErrors.quantity}</span>}
            </label>}
            {item.unit_price_paise == null && <p>Unit price was not stated; ORBIT has not inferred one.</p>}
            <label>
              Unit price (₹)
              <input
                type="number"
                min="0.01"
                step="0.01"
                value={rawInputs.unitPrice ?? rupees(item.unit_price_paise)}
                aria-invalid={Boolean(inputErrors.unitPrice)}
                aria-describedby={inputErrors.unitPrice ? "unit-price-error" : undefined}
                onChange={(event) => setItemField("unit_price_paise", event.target.value)}
              />
              {inputErrors.unitPrice && <span id="unit-price-error" className="validation-note">{inputErrors.unitPrice}</span>}
            </label>
            <p>Calculated item total: <strong>₹{rupees(itemTotal)}</strong></p>
            {fields.stated_total_paise != null && (
              <div className="total-reconciliation" aria-label="Item total reconciliation">
                <p>
                  Stated transaction total: <strong>{money(fields.stated_total_paise)}</strong>.
                  Calculated item total: <strong>{money(itemTotal)}</strong>.
                </p>
                <label>
                  Resolve the difference
                  <select
                    value={fields.item_total_resolution ?? ""}
                    onChange={(event) => setFields((current) => ({
                      ...current,
                      item_total_resolution: event.target.value
                        ? event.target.value as "USE_ITEM_TOTAL" | "USE_STATED_TOTAL"
                        : undefined,
                    }))}
                  >
                    <option value="">Choose explicitly before confirming</option>
                    <option value="USE_ITEM_TOTAL">Use calculated item total ({money(itemTotal)})</option>
                    <option value="USE_STATED_TOTAL">Use stated total ({money(fields.stated_total_paise)})</option>
                  </select>
                </label>
                {fields.item_total_resolution === "USE_STATED_TOTAL"
                  && itemTotal !== fields.stated_total_paise
                  && <p className="validation-note">Adjust quantity or unit price until the calculated total equals the stated total.</p>}
              </div>
            )}
          </div>
        )}
        {!item && (
          <label>
            {isExpense ? "Expense amount (₹)" : isPayment ? "Payment amount (₹)" : "Transaction amount (₹)"}
            <input
              type="number"
              min="0.01"
              step="0.01"
              value={rawInputs.amount ?? rupees(amountValue)}
              aria-invalid={Boolean(inputErrors.amount)}
              aria-describedby={inputErrors.amount ? "amount-error" : undefined}
              onChange={(event) => setAmount(event.target.value)}
            />
            {inputErrors.amount && <span id="amount-error" className="validation-note">{inputErrors.amount}</span>}
          </label>
        )}
        <label>
          Business date
          <input
            type="date"
            value={fields.business_date ?? ""}
            onChange={(event) => setFields((current) => ({ ...current, business_date: event.target.value || undefined }))}
          />
        </label>
        {isExpense && (
          <label>
            Description
            <input
              value={fields.description ?? ""}
              onChange={(event) => setFields((current) => ({ ...current, description: event.target.value }))}
            />
          </label>
        )}
        {(isSale || isPurchase) && (
          <div className="plain-language-followup">
            <label htmlFor="transaction-payment-followup">
              {isSale
                ? (language === "hi" ? "क्या ग्राहक ने पैसे दिए?" : language === "gu" ? "ગ્રાહકે પૈસા આપ્યા?" : "Did the customer pay?")
                : (language === "hi" ? "क्या आपने सामान वाले को पैसे दिए?" : language === "gu" ? "શું તમે માલ આપનારને પૈસા આપ્યા?" : "Did you pay the supplier?")}
              <select
                id="transaction-payment-followup"
                value={isSale
                  ? fields.sale_payment_confirmed !== true ? "" : fields.payment_received_paise === 0 ? "UNPAID"
                    : fields.payment_received_paise === amountValue ? "PAID" : "PARTIAL"
                  : fields.purchase_payment_confirmed !== true ? "" : fields.payment_made_paise === 0 ? "UNPAID"
                    : fields.payment_made_paise === amountValue ? "PAID" : "PARTIAL"}
                onChange={(event) => {
                  const choice = event.target.value;
                  if (isSale) setFields((current) => ({
                    ...current,
                    sale_payment_confirmed: choice !== "",
                    payment_received_paise: choice === "UNPAID" ? 0 : choice === "PAID" ? amountValue : undefined,
                  }));
                  else setFields((current) => ({
                    ...current,
                    purchase_payment_confirmed: choice !== "",
                    payment_made_paise: choice === "UNPAID" ? 0 : choice === "PAID" ? amountValue : undefined,
                  }));
                }}
              >
                <option value="">{language === "hi" ? "पहले बताएं" : language === "gu" ? "પહેલાં કહો" : "Choose one"}</option>
                <option value="UNPAID">{language === "hi" ? "अभी नहीं" : language === "gu" ? "હજુ નહીં" : "Not yet"}</option>
                <option value="PAID">{language === "hi" ? "हाँ, पूरे पैसे" : language === "gu" ? "હા, બધા પૈસા" : "Yes, all of it"}</option>
                <option value="PARTIAL">{language === "hi" ? "कुछ पैसे" : language === "gu" ? "થોડા પૈસા" : "Some of it"}</option>
              </select>
            </label>
            {isSale && fields.sale_payment_confirmed === true && fields.payment_received_paise == null
              && <label>{language === "hi" ? "कितने पैसे मिले?" : language === "gu" ? "કેટલા પૈસા મળ્યા?" : "How much did the customer pay?"}
                <input type="number" min="0.01" step="0.01" value={rawInputs.payment_received_paise ?? ""}
                  onChange={(event) => setFollowupPayment("payment_received_paise", event.target.value)} />
                {inputErrors.payment_received_paise && <span className="validation-note">{inputErrors.payment_received_paise}</span>}
              </label>}
            {isPurchase && fields.purchase_payment_confirmed === true && fields.payment_made_paise == null
              && <label>{language === "hi" ? "कितने पैसे दिए?" : language === "gu" ? "કેટલા પૈસા આપ્યા?" : "How much did you pay?"}
                <input type="number" min="0.01" step="0.01" value={rawInputs.payment_made_paise ?? ""}
                  onChange={(event) => setFollowupPayment("payment_made_paise", event.target.value)} />
                {inputErrors.payment_made_paise && <span className="validation-note">{inputErrors.payment_made_paise}</span>}
              </label>}
            {fields.sale_payment_confirmed && fields.payment_received_paise != null
              && fields.payment_received_paise !== 0 && fields.payment_received_paise !== amountValue
              && <p>{language === "hi" ? "बाकी रकम ग्राहक से लेनी है।" : language === "gu" ? "બાકીના પૈસા ગ્રાહક પાસેથી લેવાના છે." : "The remaining amount is still due from the customer."}</p>}
            {fields.purchase_payment_confirmed && fields.payment_made_paise != null
              && fields.payment_made_paise !== 0 && fields.payment_made_paise !== amountValue
              && <p>{language === "hi" ? "बाकी रकम सप्लायर को देनी है।" : language === "gu" ? "બાકીના પૈસા સપ્લાયરને આપવાના છે." : "The remaining amount is still due to the supplier."}</p>}
          </div>
        )}
        {isPayment && (
          <label>
            {voiceText(language, isSupplierPayment ? "supplierAllocationQuestion" : "allocationQuestion")}
            <select
              value={fields.unallocated_classification ?? ""}
              onChange={(event) => setFields((current) => ({
                ...current,
                unallocated_classification: event.target.value as "ADVANCE" | "UNALLOCATED" | undefined,
              }))}
            >
              <option value="">{voiceText(language, "chooseReceipt")}</option>
              <option value="ADVANCE">{voiceText(language, isSupplierPayment ? "supplierAdvance" : "advance")}</option>
              <option value="UNALLOCATED">{voiceText(language, isSupplierPayment ? "supplierUnallocated" : "unallocated")}</option>
            </select>
          </label>
        )}
      </div>
      {missing.length > 0 && (
        <p className="validation-note">{voiceText(language, "completeDetails")}</p>
      )}
      {missing.includes("resolve_item_total") && !fields.stated_total_paise && (
        <p className="validation-note">The item total must match the transaction total before confirmation.</p>
      )}
      {hasUnsavedChanges && (
        <p className="validation-note">Save your edits first. Confirmation applies only to the latest reviewed draft.</p>
      )}
      <div className="review-actions">
        <button className="button secondary" onClick={() => void onSave(fields)} disabled={busy || !hasUnsavedChanges || Object.keys(inputErrors).length > 0}>
          Save draft changes
        </button>
        <button
          className="button primary confirm-action"
          onClick={() => void onConfirm()}
          disabled={busy || draft.status !== "READY" || hasUnsavedChanges || Object.keys(inputErrors).length > 0}
        >
          Confirm and save record
        </button>
        <button className="button cancel-action" onClick={() => void onCancel()} disabled={busy}>
          Cancel draft
        </button>
      </div>
      <p className="hint">Confirming saves this exact draft. Editing it invalidates the previous review.</p>
    </section>
  );
}
