import { useCallback, useEffect, useMemo, useState } from "react";
import DraftReview from "./components/DraftReview";
import ActionReview from "./components/ActionReview";
import AllocationPanel from "./components/AllocationPanel";
import TransactionHistory from "./components/TransactionHistory";
import LedgerRegister from "./components/LedgerRegister";
import BusinessAssistant from "./components/BusinessAssistant";
import VoiceComposer from "./components/VoiceComposer";
import AuthSetup from "./components/AuthSetup";
import EntityManager from "./components/EntityManager";
import { api } from "./services/apiClient";
import { speakAfterVoiceDiscovery } from "./services/voiceService";
import { buildDraftSummary, voiceText } from "./services/voiceCopy";
import { calculateLineTotalPaise, formatRupees } from "./utils/exactDecimal";
import type {
  Draft,
  DraftFields,
  Business,
  Entity,
  Payment,
  Product,
  ProposedAction,
  Summary,
  Transaction,
} from "./types";

type Page = "Home" | "Transactions" | "Business Assistant" | "Payments" | "Inventory" | "Entities" | "Settings" | "History";
const pages: Page[] = ["Home", "Transactions", "Payments", "Business Assistant", "Inventory", "Entities", "Settings", "History"];
const pageDescriptions: Record<Page, string> = {
  Home: "Your universal voice and typed entry point.",
  Payments: "Receipts, supplier payments and their allocations.",
  Inventory: "Products and quantities from recorded stock movements.",
  Entities: "Create and manage customers, suppliers, products, services and reference data.",
  Settings: "Update business setup and language preferences.",
  History: "Confirmed transactions and their append-only audit trail.",
  Transactions: "All saved sales, purchases, expenses and payments in one filtered register.",
  "Business Assistant": "Read-only answers based on this business’s saved records.",
};
const money = (paise: number) => formatRupees(paise);
const quantity = (milli: number) => (milli / 1000).toLocaleString("en-IN");
type CorrectionTarget = "saleAmount" | "paymentAmount" | "customer" | "product" | "quantity" | "unit";

function announce(text: string, language: string, locale: string) {
  void speakAfterVoiceDiscovery(text, locale).then((result) => {
    if (result === "unavailable") {
      window.dispatchEvent(new CustomEvent("orbit-voice-unavailable", { detail: language }));
    }
  });
}

function asciiDigits(text: string): string {
  return text.replace(/[\u0ae6-\u0aef]/g, (digit) => String(digit.charCodeAt(0) - 0x0ae6))
    .replace(/[\u0966-\u096f]/g, (digit) => String(digit.charCodeAt(0) - 0x0966));
}
function parseSpokenNumber(text: string): number | null {
  const token = asciiDigits(text).match(/\d[\d,]*(?:\.\d{1,3})?/u)?.[0];
  if (!token) return null;
  const value = Number(token.replace(/,/g, ""));
  return Number.isFinite(value) && value > 0 ? value : null;
}

function spokenCorrectionTarget(text: string): CorrectionTarget | null {
  if (/(payment|\u0aaa\u0ac1\u0a95\u0ab5\u0aa3\u0ac0|\u092d\u0941\u0917\u0924\u093e\u0928|\u092e\u093f\u0932\u0947)/u.test(text)) return "paymentAmount";
  if (/(customer|\u0a97\u0acd\u0ab0\u0abe\u0ab9\u0a95|\u0917\u094d\u0930\u093e\u0939\u0915|\u092a\u093e\u0930\u094d\u091f\u0940)/u.test(text)) return "customer";
  if (/(product|item|\u0a89\u0aa4\u0acd\u0aaa\u0abe\u0aa6\u0aa8|\u0ab5\u0ab8\u0acd\u0aa4\u0ac1|\u0938\u093e\u092e\u093e\u0928|\u0935\u0938\u094d\u0924\u0941)/u.test(text)) return "product";
  if (/(quantity|\u0a9c\u0aa5\u0acd\u0aa5\u0acb|\u0aaa\u0acd\u0ab0\u0aae\u0abe\u0aa3|\u092e\u093e\u0924\u094d\u0930\u093e|\u092a\u094d\u0930\u092e\u093e\u0923)/u.test(text)) return "quantity";
  if (/(unit|\u0a8f\u0a95\u0aae|\u0a8f\u0a95\u0abe\u0a88|\u0907\u0915\u093e\u0908|\u092f\u0942\u0928\u093f\u091f)/u.test(text)) return "unit";
  if (/(amount|\u0ab0\u0a95\u0aae|\u0930\u0915\u092e)/u.test(text)) return "saleAmount";
  return null;
}
function cleanCorrectionValue(text: string): string {
  return text.replace(/^\s*(?:(?:customer|product|item|unit)\s*|\u0a97\u0acd\u0ab0\u0abe\u0ab9\u0a95(?:\u0aa8\u0ac1\u0a82\s+\u0aa8\u0abe\u0aae)?\s*|\u0917\u094d\u0930\u093e\u0939\u0915(?:\s+\u0915\u093e\s+\u0928\u093e\u092e)?\s*|\u0a89\u0aa4\u0acd\u0aaa\u0abe\u0aa6\u0aa8\s*|\u0938\u093e\u092e\u093e\u0928\s*)/iu, "")
    .replace(/\s*(?:is|hai|\u0939\u0948|\u0a9b\u0ac7|\u0a9b\u0ac7\.|\u0939\u0948\u0902|\u0939\u0942\u0901)\s*$/iu, "")
    .replace(/[.!?,\u0964]+$/u, "").trim();
}
export default function App() {
  const [authChecked, setAuthChecked] = useState(false);
  const [business, setBusiness] = useState<Business | null>(null);
  const [page, setPageState] = useState<Page>("Home");
  const [summary, setSummary] = useState<Summary | null>(null);
  const [customers, setCustomers] = useState<Entity[]>([]);
  const [suppliers, setSuppliers] = useState<Entity[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [payments, setPayments] = useState<Payment[]>([]);
  const [audit, setAudit] = useState<Array<Record<string, unknown>>>([]);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [savedDrafts, setSavedDrafts] = useState<Draft[]>([]);
  const [awaitingCorrection, setAwaitingCorrection] = useState<CorrectionTarget | null>(null);
  const [allocationPayment, setAllocationPayment] = useState<Payment | null>(null);
  const [pendingAction, setPendingAction] = useState<ProposedAction | null>(null);
  const [actionBeforeSummary, setActionBeforeSummary] = useState("");
  const [actionIdempotencyKey, setActionIdempotencyKey] = useState("");
  const [busy, setBusy] = useState(false);
  const [dataState, setDataState] = useState<"loading" | "ready" | "error">("loading");
  const [error, setErrorState] = useState("");
  const [notice, setNoticeState] = useState("");
  const [refreshWarning, setRefreshWarning] = useState("");
  function setError(message: string) {
    setErrorState(message);
    if (message) setNoticeState("");
  }
  function setNotice(message: string) {
    setNoticeState(message);
    if (message) setErrorState("");
  }
  function setPage(nextPage: Page) {
    setPageState(nextPage);
    setErrorState("");
    setNoticeState("");
    setRefreshWarning("");
  }
  const allowedSpeechLanguages = ["en", "hi", "gu"];
  const recognitionLanguage = typeof business?.preferences.recognition_language === "string"
    && allowedSpeechLanguages.includes(business.preferences.recognition_language)
    ? business.preferences.recognition_language
    : allowedSpeechLanguages.includes(business?.interface_language ?? "")
      ? business?.interface_language ?? "en"
      : "en";
  const readbackLanguage = typeof business?.preferences.speech_language === "string"
    && allowedSpeechLanguages.includes(business.preferences.speech_language)
    ? business.preferences.speech_language
    : allowedSpeechLanguages.includes(business?.interface_language ?? "")
      ? business?.interface_language ?? "en"
      : recognitionLanguage;

  async function saveRecognitionLanguage(language: string) {
    if (!business || !allowedSpeechLanguages.includes(language)) return;
    const updated = await api.updateBusiness({
      preferences: { ...business.preferences, recognition_language: language },
    });
    setBusiness(updated);
  }

  async function saveReadbackLanguage(language: string) {
    if (!business || !allowedSpeechLanguages.includes(language)) return;
    const updated = await api.updateBusiness({
      preferences: { ...business.preferences, speech_language: language },
    });
    setBusiness(updated);
  }

  const refresh = useCallback(async () => {
    const [summaryResult, customerResult, supplierResult, productResult, transactionResult,
      paymentResult, auditResult, draftResult] = await Promise.all([
      api.summary(), api.customers(), api.suppliers(), api.products(),
      api.transactions(), api.payments(), api.audit(), api.activeDrafts(),
    ]);
    setSummary(summaryResult);
    setCustomers(customerResult);
    setSuppliers(supplierResult);
    setProducts(productResult);
    setTransactions(transactionResult);
    setPayments(paymentResult);
    setAudit(auditResult);
    setSavedDrafts(draftResult);
    setDataState("ready");
  }, []);

  useEffect(() => {
    void api.me()
      .then((result) => {
        setBusiness(result.business);
        setAuthChecked(true);
        void refresh();
      })
      .catch(() => {
        setBusiness(null);
        setAuthChecked(true);
        setDataState("ready");
      });
  }, [refresh]);

  useEffect(() => {
    const showError = (event: Event) => {
      const custom = event as CustomEvent<string>;
      setError(custom.detail);
    };
    window.addEventListener("orbit-error", showError);
    return () => window.removeEventListener("orbit-error", showError);
  }, []);

  const recent = useMemo(() => [
    ...transactions.map((record) => ({ id: record.id, type: record.type, amount: record.total_paise, date: record.business_date })),
    ...payments.map((record) => ({ id: record.id, type: record.type, amount: record.amount_paise, date: record.business_date })),
  ].sort((a, b) => b.date.localeCompare(a.date)).slice(0, 5), [payments, transactions]);

  async function submitCommand(transcript: string, language: string, locale: string, originalTranscript: string): Promise<"READY" | "CLARIFICATION" | "FAILED" | "UNRECOGNIZED" | "SAVED"> {
    if (draft) {
      const command = transcript.trim().toLocaleLowerCase();
      const choice = command.replace(/[.,!?\u0964]/gu, " ").replace(/\s+/gu, " ").trim();
      const cancel = /^(cancel|cancel draft|\u0ab0\u0aa6(?:\s+\u0a95\u0ab0\u0acb)?|\u0930\u0926\u094d\u0926(?:\s+\u0915\u0930\u094b)?)$/u.test(choice);
      if (cancel) {
        const cancelled = await cancelDraft();
        setAwaitingCorrection(null);
        if (cancelled) announce(voiceText(language, "cancelled"), language, locale);
        return cancelled ? "READY" : "FAILED";
      }
      let target = spokenCorrectionTarget(command) ?? awaitingCorrection;
      const isConfirm = /^(yes|confirm|correct|\u0939\u093e\u0901(?:\s+\u0938\u0939\u0940\s+\u0939\u0948)?|\u0920\u0940\u0915|\u0ab9\u0abe(?:\s+\u0ab8\u0abe\u0a9a\u0ac1\u0a82\s+\u0a9b\u0ac7)?|\u0aac\u0ab0\u0abe\u0aac\u0ab0)$/u.test(choice);
      if (isConfirm && !awaitingCorrection && draft.status === "READY") {
        const saved = await confirmDraft();
        return saved ? "SAVED" : "FAILED";
      }
      if (!target) {
        const message = voiceText(language, "pendingDraft");
        setError(message);
        announce(message, language, locale);
        return "CLARIFICATION";
      }
      const fields: DraftFields = { ...draft.fields };
      const numeric = parseSpokenNumber(command);
      const textValue = cleanCorrectionValue(transcript).replace(/^\s*(?:amount|payment|quantity|unit)\s*/i, "").trim();
      const currentItem = fields.items?.[0];
      const currentProduct = fields.proposed_product;
      const currentQuantity = currentProduct?.quantity_milli ?? currentItem?.quantity_milli;
      if (target === "saleAmount" || target === "paymentAmount" || target === "quantity") {
        if (numeric == null) {
          setAwaitingCorrection(target);
          const key = target === "saleAmount" ? "askSaleAmount" : target === "paymentAmount" ? "askPayment" : "askQuantity";
          announce(voiceText(language, key), language, locale);
          return "CLARIFICATION";
        }
        if (target === "saleAmount") {
          const paise = Math.round(numeric * 100);
          if (currentItem?.unit_price_paise != null && currentQuantity) {
            const unitPrice = Math.round(paise * 1000 / currentQuantity);
            if (calculateLineTotalPaise(currentQuantity, unitPrice) !== paise) {
              setAwaitingCorrection("saleAmount");
              announce(voiceText(language, "askSaleAmount"), language, locale);
              return "CLARIFICATION";
            }
            fields.items = [{ ...currentItem, unit_price_paise: unitPrice, line_total_paise: paise }];
          } else if (currentItem) fields.items = [{ ...currentItem, line_total_paise: paise }];
          else if (fields.proposed_product) fields.proposed_product = { ...fields.proposed_product, line_total_paise: paise };
          fields.amount_paise = paise;
          fields.total_paise = paise;
          fields.stated_total_paise = paise;
        } else if (target === "paymentAmount") {
          const payment = Math.round(numeric * 100);
          const saleTotal = fields.total_paise ?? fields.amount_paise ?? currentItem?.line_total_paise ?? currentProduct?.line_total_paise;
          if (saleTotal == null || payment > saleTotal) {
            setError(voiceText(language, "askPayment"));
            announce(voiceText(language, "askPayment"), language, locale);
            return "CLARIFICATION";
          }
          fields.payment_received_paise = payment;
        } else {
          const unit = transcript.match(/(?:\bkg\b|\bkilo(?:s)?\b|\bg\b|\bgram(?:s)?\b|\bpiece(?:s)?\b|\bpcs\b)/i)?.[0]
            ?? currentProduct?.unit_label ?? products.find((product) => product.id === currentItem?.product_id)?.unit_label;
          if (!unit) {
            setAwaitingCorrection("unit");
            announce(voiceText(language, "askUnit"), language, locale);
            return "CLARIFICATION";
          }
          const milli = Math.round(numeric * 1000);
          if (currentItem) {
            const unitPrice = currentItem.unit_price_paise;
            const calculatedTotal = unitPrice == null ? currentItem.line_total_paise : calculateLineTotalPaise(milli, unitPrice);
            if (calculatedTotal == null) { setError(voiceText(language, "retry")); return "CLARIFICATION"; }
            const total = calculatedTotal;
            fields.items = [{ ...currentItem, quantity_milli: milli, line_total_paise: total }];
            fields.amount_paise = total;
            fields.total_paise = total;
          } else if (currentProduct) fields.proposed_product = { ...currentProduct, quantity_milli: milli, unit_label: unit };
          else {
            setAwaitingCorrection("quantity");
            announce(voiceText(language, "askProduct"), language, locale);
            return "CLARIFICATION";
          }
        }
      } else if (!textValue || textValue === command) {
        setAwaitingCorrection(target);
        const key = target === "customer" ? "askCustomer" : target === "product" ? "askProduct" : "askUnit";
        announce(voiceText(language, key), language, locale);
        return "CLARIFICATION";
      } else if (target === "customer") {
        const match = customers.find((entity) => entity.name.toLocaleLowerCase() === textValue.toLocaleLowerCase());
        delete fields.customer_id;
        fields.proposed_customer = match ? undefined : { name: textValue };
        if (match) fields.customer_id = match.id;
      } else if (target === "product") {
        const match = products.find((product) => product.name.toLocaleLowerCase() === textValue.toLocaleLowerCase());
        if (currentItem && match) {
          fields.items = [{ ...currentItem, product_id: match.id }];
          delete fields.proposed_product;
        } else {
          fields.proposed_product = { name: textValue, unit_label: currentProduct?.unit_label ?? "unit", quantity_milli: currentQuantity, line_total_paise: currentProduct?.line_total_paise ?? currentItem?.line_total_paise };
          if (!currentItem) delete fields.items;
        }
      } else {
        const match = products.find((product) => product.id === currentItem?.product_id);
        const unit = textValue.replace(/\s*(?:is|hai|\u0939\u0948|\u0ab5\u0ac7)$/iu, "").trim();
        if (currentProduct) fields.proposed_product = { ...currentProduct, unit_label: unit };
        else if (match && match.unit_label.toLocaleLowerCase() === unit.toLocaleLowerCase()) return "CLARIFICATION";
        else {
          setError(voiceText(language, "askUnit"));
          return "CLARIFICATION";
        }
      }
      setAwaitingCorrection(null);
      const updated = await saveDraft(fields);
      if (!updated) return "FAILED";
      const revised = buildDraftSummary(readbackLanguage, updated, customers, suppliers, products);
      if (revised) announce(`${revised} ${voiceText(readbackLanguage, "readback")}`, readbackLanguage, `${readbackLanguage}-IN`);
      return updated.status === "READY" ? "READY" : "CLARIFICATION";
    }    setBusy(true);
    setError("");
    setNotice("");
    setRefreshWarning("");
    try {
      const interpreted = await api.interpret(
        transcript,
        language as "en" | "hi" | "gu",
        locale as "en-IN" | "hi-IN" | "gu-IN",
      );
      if (!interpreted.intent) {
        setError(voiceText(language, "unsupported"));
        return "UNRECOGNIZED";
      }
      if (interpreted.fields.invalid_amount) {
        setError(voiceText(language, "retry"));
        return "FAILED";
      }
      const unknownProduct = interpreted.ambiguities.find(
        (ambiguity) => ambiguity.reason === "unknown_product",
      );
      if (unknownProduct) {
        const candidate = "candidate" in unknownProduct ? unknownProduct.candidate : undefined;
        setNotice(
          candidate
            ? `“${candidate}” is not in the product list. Review and approve it as a proposed new product.`
            : "A new product is proposed. Review it before confirming.",
        );
      }
      const created = await api.createDraft(interpreted.intent, {
        ...interpreted.fields,
        source_transcript: originalTranscript,
        source_language: language as "en" | "hi" | "gu",
        recognition_locale: locale as "en-IN" | "hi-IN" | "gu-IN",
      });
      setDraft(created);
      setSavedDrafts((current) => [created, ...current.filter((item) => item.id !== created.id)]);
      setAwaitingCorrection(null);
      const summaryText = buildDraftSummary(readbackLanguage, created, customers, suppliers, products);
      const needsAllocation = created.intent === "CUSTOMER_RECEIPT" && !created.fields.unallocated_classification;
      const paymentFollowup = created.intent === "SALE" && created.fields.sale_payment_confirmed !== true
        ? "salePaymentQuestion"
        : created.intent === "PURCHASE" && created.fields.purchase_payment_confirmed !== true
          ? "purchasePaymentQuestion"
          : null;
      const followup = needsAllocation ? "allocationQuestion" : paymentFollowup;
      if (summaryText) announce(`${summaryText} ${followup ? voiceText(readbackLanguage, followup) : voiceText(readbackLanguage, "readback")}`, readbackLanguage, `${readbackLanguage}-IN`);
      setNotice(followup
        ? voiceText(language, followup)
        : voiceText(language, interpreted.ambiguities.length ? "clarification" : "ready"));
      return created.status === "READY" ? "READY" : "CLARIFICATION";
    } catch (reason) {
      setError(voiceText(language, "failed"));
      announce(voiceText(language, "failed"), language, locale);
      return "FAILED";
    } finally {
      setBusy(false);
    }
  }

  async function saveDraft(fields: DraftFields): Promise<Draft | null> {
    if (!draft) return null;
    setBusy(true);
    setError("");
    try {
      const updated = await api.updateDraft(draft, fields);
      setDraft(updated);
      setSavedDrafts((current) => current.map((item) => item.id === updated.id ? updated : item));
      setNotice(voiceText(readbackLanguage, "draftUpdated"));
      return updated;
    } catch (reason) {
      setError(voiceText(readbackLanguage, "failed"));
      announce(voiceText(readbackLanguage, "failed"), readbackLanguage, `${readbackLanguage}-IN`);
      return null;
    } finally {
      setBusy(false);
    }
  }

  async function confirmDraft(): Promise<boolean> {
    if (!draft) return false;
    setBusy(true);
    setError("");
    setNotice("");
    setRefreshWarning("");
    try {
      await api.confirmDraft(draft);
    } catch (reason) {
      setError(voiceText(readbackLanguage, "failed"));
      setBusy(false);
      announce(voiceText(readbackLanguage, "failed"), readbackLanguage, `${readbackLanguage}-IN`);
      return false;
    }
    setDraft(null);
    setSavedDrafts((current) => current.filter((item) => item.id !== draft.id));
    setAwaitingCorrection(null);
    setNotice("Record saved and confirmed by the backend.");
    try {
      await refresh();
    } catch {
      setRefreshWarning("The record was saved, but the dashboard could not refresh. Reload to see the latest totals.");
    } finally {
      setBusy(false);
    }
    announce(voiceText(readbackLanguage, "saved"), readbackLanguage, `${readbackLanguage}-IN`);
    return true;
  }

  async function cancelDraft(): Promise<boolean> {
    if (!draft) return false;
    setBusy(true);
    setError("");
    try {
      await api.cancelDraft(draft);
      setDraft(null);
      setSavedDrafts((current) => current.filter((item) => item.id !== draft.id));
      setAwaitingCorrection(null);
      setNotice("Draft cancelled. No business record was created.");
      return true;
    } catch (reason) {
      setError(voiceText(readbackLanguage, "failed"));
      announce(voiceText(readbackLanguage, "failed"), readbackLanguage, `${readbackLanguage}-IN`);
      return false;
    } finally {
      setBusy(false);
    }
  }

  function rememberAction(action: ProposedAction, beforeSummary: string) {
    setPendingAction(action);
    setActionBeforeSummary(beforeSummary);
    setActionIdempotencyKey(globalThis.crypto?.randomUUID?.() ?? `orbit-${Date.now()}-${action.id}`);
    setError("");
    setNotice("Review the exact proposed change and its record versions before approving.");
  }

  async function proposeAllocation(allocations: Array<{ transaction_id: string; amount_paise: number }>) {
    if (!allocationPayment) return;
    setBusy(true);
    try {
      const targetVersions = Object.fromEntries([
        [allocationPayment.id, allocationPayment.version],
        ...allocations.map((item) => {
          const transaction = transactions.find((candidate) => candidate.id === item.transaction_id);
          return [item.transaction_id, transaction?.version ?? -1];
        }),
      ]);
      const action = await api.proposeAction({
        kind: "ALLOCATE_PAYMENT",
        payment_id: allocationPayment.id,
        allocations,
        target_versions: targetVersions,
      });
      rememberAction(action, `${allocationPayment.type} · ${money(allocationPayment.amount_paise)} · remaining ${money(allocationPayment.unallocated_paise)}`);
      setAllocationPayment(null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not propose allocation.");
    } finally {
      setBusy(false);
    }
  }

  async function proposeRelease(payment: Payment, allocationEventId: string, transactionId: string) {
    setBusy(true);
    try {
      const transaction = transactions.find((candidate) => candidate.id === transactionId);
      if (!transaction) throw new Error("The allocation target is unavailable.");
      const action = await api.proposeAction({
        kind: "RELEASE_ALLOCATIONS",
        payment_id: payment.id,
        allocation_event_ids: [allocationEventId],
        target_versions: { [payment.id]: payment.version, [transaction.id]: transaction.version },
      });
      rememberAction(action, `${payment.type} allocation · ${money(payment.amount_paise)} payment`);
      setAllocationPayment(null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not propose release.");
    } finally {
      setBusy(false);
    }
  }

  async function confirmActionPhrase(phrase: string) {
    if (!pendingAction) return;
    setBusy(true);
    try {
      const updated = await api.confirmAction(pendingAction, phrase);
      setPendingAction(updated);
      setNotice("Separate destructive confirmation recorded. Approval is still required.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Destructive confirmation failed.");
    } finally {
      setBusy(false);
    }
  }

  async function approveAction() {
    if (!pendingAction) return;
    setBusy(true);
    try {
      await api.approveAction(pendingAction, actionIdempotencyKey);
      setPendingAction(null);
      setNotice("Approved action applied by the backend.");
      announce("Approved change applied.", readbackLanguage, `${readbackLanguage}-IN`);
      await refresh();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Action approval failed.");
    } finally {
      setBusy(false);
    }
  }

  async function cancelAction() {
    if (!pendingAction) return;
    setBusy(true);
    try {
      await api.cancelAction(pendingAction);
      setPendingAction(null);
      setNotice("Proposal cancelled. The original business records remain unchanged.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not cancel proposal.");
    } finally {
      setBusy(false);
    }
  }

  if (!authChecked) {
    return <main className="auth-shell"><p className="status-message" role="status">Checking local session…</p></main>;
  }

  if (!business) {
    return (
      <AuthSetup onAuthenticated={(createdBusiness) => {
        setBusiness(createdBusiness);
        void refresh();
      }} />
    );
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-inner">
          <a className="wordmark" href="#home" onClick={(event) => { event.preventDefault(); setPage("Home"); }}>
            <span className="wordmark-icon" aria-hidden="true">O</span>
            <span className="wordmark-copy">ORBIT<small>Dukaan ki har baat, ORBIT ke saath.</small></span>
          </a>
          <nav className="main-nav" aria-label="Main navigation">
            {pages.map((item) => (
              <button
                key={item}
                className={page === item ? "nav-link active" : "nav-link"}
                onClick={() => setPage(item)}
                aria-current={page === item ? "page" : undefined}
              >
                {item}
              </button>
            ))}
          </nav>
          <span className="topbar-demo">
            <span className="demo-dot" /> {business?.name ?? "LOCAL DEMO"}
            <button type="button" className="text-link" onClick={async () => {
              await api.logout();
              setBusiness(null);
              setAuthChecked(true);
            }}>Sign out</button>
          </span>
        </div>
      </header>

      <main>
        {page === "Home" ? (
          <section className="home-hero" aria-labelledby="home-title">
            <div className="home-copy">
              <p className="eyebrow">VOICE-FIRST BUSINESS BOOKKEEPING</p>
              <h1 id="home-title">Keep business moving.<br /><span>Just say it.</span></h1>
              <p className="home-description">
                One simple place to record the everyday. Speak or type what happened, then review it before it enters your books.
              </p>
              <div className="intent-list" aria-label="Supported activities">
                {["Sales", "Purchases", "Expenses", "Customer receipts", "Supplier payments"].map((item) => (
                  <span className="intent-chip" key={item}>{item}</span>
                ))}
              </div>
              <div className="home-promise">
                <span className="promise-mark" aria-hidden="true">✓</span>
                <span><strong>Nothing is saved without your confirmation.</strong><small>Every detail stays yours to review first.</small></span>
              </div>
            </div>
          </section>
        ) : (
          <>
            <section className="screen-heading">
              <div>
                <p className="eyebrow">YOUR BUSINESS / {page.toUpperCase()}</p>
                <h1>{page}</h1>
                <p>{pageDescriptions[page]}</p>
              </div>
              <span className="screen-note"><span className="demo-dot" /> FICTIONAL LOCAL DEMO</span>
            </section>
          </>
        )}
        {page === "Home" && (
          <VoiceComposer busy={busy} compact initialLanguage={recognitionLanguage}
            onLanguageChange={saveRecognitionLanguage} onSubmit={submitCommand} />
        )}

        {(error || notice || refreshWarning) && (
          <div className="feedback-stack">
            {error && <div className="alert error" role="alert">{error}</div>}
            {notice && <div className="alert success" role="status">{notice}</div>}
            {refreshWarning && <div className="alert warning" role="alert">{refreshWarning}</div>}
          </div>
        )}
        {draft && (
          <DraftReview
            key={draft.id}
            draft={draft}
            language={readbackLanguage}
            customers={customers}
            suppliers={suppliers}
            products={products}
            busy={busy}
            onSave={async (fields) => { await saveDraft(fields); }}
            onConfirm={async () => { await confirmDraft(); }}
            onCancel={async () => { await cancelDraft(); }}
          />
        )}
        {savedDrafts.length > 0 && (
          <section className="card saved-drafts" aria-labelledby="saved-drafts-title">
            <h2 id="saved-drafts-title">Unfinished drafts</h2>
            <p>{draft ? "Complete or cancel the current draft before switching." : "Resume a saved draft or cancel it explicitly."}</p>
            <ul>
              {savedDrafts.map((item) => (
                <li key={item.id}>
                  <span>{item.intent.replaceAll("_", " ")} · {item.status} · {item.fields.business_date ?? "Date needs confirmation"}</span>
                  <button type="button" className="button secondary" disabled={busy || Boolean(draft)}
                    onClick={() => { setDraft(item); setError(""); setNotice("Draft resumed. Review and save your changes before confirming."); }}>
                    Resume
                  </button>
                  {item.id === draft?.id && <span aria-current="true">Current draft</span>}
                </li>
              ))}
            </ul>
          </section>
        )}
        {pendingAction && (
          <ActionReview
            action={pendingAction}
            beforeSummary={actionBeforeSummary}
            busy={busy}
            onDestructiveConfirm={confirmActionPhrase}
            onApprove={approveAction}
            onCancel={cancelAction}
          />
        )}

        {page === "Home" && (
          <div className="home-overview">
            <section className="overview-panel">
              <div className="section-heading">
                <p className="eyebrow">AT A GLANCE</p>
                <h2>Business summary</h2>
                <p>Gross activity and outstanding balances, kept separate.</p>
              </div>
              <SummaryCards summary={summary} dataState={dataState} />
            </section>
            <section className="page-card activity-card">
              <div className="surface-heading">
                <div>
                  <p className="eyebrow">LATEST</p>
                  <h2>Recent activity</h2>
                  <p>Confirmed records only</p>
                </div>
                <button className="text-link" onClick={() => setPage("History")}>View history <span aria-hidden="true">→</span></button>
              </div>
              <ActivityList items={recent} state={dataState} />
            </section>
          </div>
        )}
        {page === "Payments" && (
          <section className="page-card">
            <div className="surface-heading">
              <div>
                <p className="eyebrow">MONEY IN · MONEY OUT</p>
                <h2>Payment activity</h2>
                <p>Receipts and supplier payments stay separate from transaction totals.</p>
              </div>
              {dataState === "ready" && <span className="record-count">{payments.length} {payments.length === 1 ? "record" : "records"}</span>}
            </div>
            <div className="table-wrap">
              <table className="data-table">
                <thead><tr><th>Payment</th><th>Date</th><th>Amount</th><th>Allocated</th><th>Remaining</th><th>Classified as</th><th>Actions</th></tr></thead>
                <tbody>
                  {dataState !== "ready" ? (
                    <EmptyRow colSpan={7} text={dataState === "loading" ? "Loading payment activity…" : "Payment activity could not be loaded."} />
                  ) : payments.map((payment) => (
                    <tr key={payment.id}>
                      <td><span className="payment-type">{payment.type.replaceAll("_", " ")}</span></td>
                      <td>{payment.business_date}</td>
                      <td className="amount-cell">{money(payment.amount_paise)}</td>
                      <td>{money(payment.allocated_paise)}</td>
                      <td>{money(payment.unallocated_paise)}</td>
                      <td><span className="classification">{payment.unallocated_classification}</span></td>
                      <td>
                        {!payment.reversed ? (
                          <div className="table-actions">
                            <button
                              className="table-action"
                              disabled={busy || (payment.unallocated_paise <= 0 && !payment.allocations?.length)}
                              onClick={() => setAllocationPayment(payment)}
                            >Allocations</button>
                            <button
                              className="table-action reversal-action"
                              disabled={busy}
                              onClick={async () => {
                                try {
                                  const action = await api.proposeAction({
                                    kind: "REVERSE_PAYMENT",
                                    payment_id: payment.id,
                                    reason: "User-requested reversal",
                                    target_versions: {
                                      [payment.id]: payment.version,
                                      ...(payment.allocations ?? []).reduce<Record<string, number>>((versions, allocation) => {
                                        const transaction = transactions.find((item) => item.id === allocation.transaction_id);
                                        const version = allocation.transaction_version ?? transaction?.version;
                                        if (version != null) versions[allocation.transaction_id] = version;
                                        return versions;
                                      }, {}),
                                    },
                                  });
                                  rememberAction(action, `${payment.type} · ${money(payment.amount_paise)} · ${money(payment.allocated_paise)} allocated`);
                                } catch (reason) {
                                  setError(reason instanceof Error ? reason.message : "Could not propose reversal.");
                                }
                              }}
                            >Reverse</button>
                          </div>
                        ) : <span className="muted-label">Reversed</span>}
                      </td>
                    </tr>
                  ))}
                  {dataState === "ready" && payments.length === 0 && <EmptyRow colSpan={7} text="No payments recorded yet. Use the universal entry above to add a receipt or supplier payment." />}
                </tbody>
              </table>
            </div>
            <p className="section-footnote">Allocating a payment to existing transactions requires a separate proposal and approval.</p>
            {allocationPayment && (
              <AllocationPanel
                payment={allocationPayment}
                transactions={transactions}
                busy={busy}
                onAllocate={proposeAllocation}
                onRelease={(eventId, transactionId) =>
                  proposeRelease(allocationPayment, eventId, transactionId)}
                onClose={() => setAllocationPayment(null)}
              />
            )}
          </section>
        )}
        {page === "Inventory" && (
          <section className="page-card">
            <div className="surface-heading">
              <div>
                <p className="eyebrow">PRODUCTS</p>
                <h2>Inventory on record</h2>
                <p>Quantities come only from explicit product-linked stock movements.</p>
              </div>
              {dataState === "ready" && <span className="record-count">{products.length} {products.length === 1 ? "product" : "products"}</span>}
            </div>
            {dataState !== "ready" ? (
              <p className="state-message">{dataState === "loading" ? "Loading products…" : "Product data could not be loaded."}</p>
            ) : products.length === 0 ? (
              <p className="state-message">No product data is available.</p>
            ) : (
              <div className="inventory-grid">
                {products.map((product) => (
                  <article className="inventory-card" key={product.id}>
                    <span className="inventory-label">PRODUCT</span>
                    <h3>{product.name}</h3>
                    <span className="inventory-unit">Measured in {product.unit_label}</span>
                    <div className="inventory-stock">
                      <span>Recorded quantity</span>
                      <strong>{product.has_stock_data ? `${quantity(product.stock_milli)} ${product.unit_label}` : "No recorded movements"}</strong>
                    </div>
                  </article>
                ))}
              </div>
            )}
            <p className="section-footnote">A zero quantity means recorded movements net to zero; it is not an independently verified count.</p>
          </section>
        )}
        {page === "Entities" && <EntityManager onChanged={refresh} />}
        {page === "Settings" && business && (
          <section className="page-card">
            <div className="surface-heading">
              <div>
                <p className="eyebrow">BUSINESS SETTINGS</p>
                <h2>{business.name}</h2>
                <p>Interface language and spoken-language preferences are separate.</p>
              </div>
            </div>
            <form className="entity-create" onSubmit={async (event) => {
              event.preventDefault();
              try {
                const updated = await api.updateBusiness({
                  name: business.name,
                  business_type: business.business_type,
                  interface_language: business.interface_language,
                  spoken_languages: business.spoken_languages,
                  preferences: business.preferences,
                });
                setBusiness(updated);
                setNotice("Business settings updated.");
              } catch (reason) {
                setError(reason instanceof Error ? reason.message : "Could not update settings.");
              }
            }}>
              <label>Business name
                <input value={business.name} maxLength={120} onChange={(event) => setBusiness({ ...business, name: event.target.value })} />
              </label>
              <label>Business type
                <input value={business.business_type} maxLength={48} onChange={(event) => setBusiness({ ...business, business_type: event.target.value })} />
              </label>
              <label>Interface language
                <select value={business.interface_language} onChange={(event) => setBusiness({ ...business, interface_language: event.target.value })}>
                  <option value="en">English</option>
                  <option value="hi">Hindi</option>
                  <option value="gu">Gujarati</option>
                </select>
              </label>
              <label>Recognition language
                <select value={recognitionLanguage} onChange={(event) => {
                  void saveRecognitionLanguage(event.target.value).catch((reason: unknown) => {
                    setError(reason instanceof Error ? reason.message : "Could not save the speech language.");
                  });
                }}>
                  <option value="en">English</option>
                  <option value="hi">Hindi</option>
                  <option value="gu">Gujarati</option>
                </select>
              </label>
              <label>Read-back language
                <select value={readbackLanguage} onChange={(event) => {
                  void saveReadbackLanguage(event.target.value).catch((reason: unknown) => {
                    setError(reason instanceof Error ? reason.message : "Could not save the read-back language.");
                  });
                }}>
                  <option value="en">Indian English</option>
                  <option value="hi">Hindi</option>
                  <option value="gu">Gujarati</option>
                </select>
              </label>
              <label>Spoken languages
                <select multiple value={business.spoken_languages} onChange={(event) => setBusiness({
                  ...business,
                  spoken_languages: Array.from(event.target.selectedOptions, (option) => option.value),
                })}>
                  <option value="en">Indian English</option>
                  <option value="hi">Hindi</option>
                  <option value="gu">Gujarati</option>
                </select>
              </label>
              <button type="submit" className="button primary">Save settings</button>
            </form>
          </section>
        )}
        {page === "History" && (
          <div className="history-layout">
            {dataState === "ready" ? (
              <TransactionHistory
                transactions={transactions}
                payments={payments}
                products={products}
                customers={customers}
                suppliers={suppliers}
                busy={busy}
                onPropose={rememberAction}
              />
            ) : (
              <section className="page-card">
                <div className="surface-heading"><h2>Transactions</h2></div>
                <p className="state-message">{dataState === "loading" ? "Loading transaction history…" : "Transaction history could not be loaded."}</p>
              </section>
            )}
            <section className="page-card">
              <div className="surface-heading">
                <div>
                  <p className="eyebrow">APPEND-ONLY RECORD</p>
                  <h2>Audit trail</h2>
                  <p>Changes and approvals for this local demo.</p>
                </div>
              </div>
              <ul className="audit-list">
                {dataState === "loading" ? <li className="empty-state">Loading audit history…</li> : null}
                {dataState === "error" ? <li className="empty-state">Audit history could not be loaded.</li> : null}
                {dataState === "ready" && audit.map((entry) => (
                  <li key={String(entry.id)}>
                    <strong>{String(entry.action)}</strong>
                    <span>{String(entry.target_type)} · {String(entry.target_id)}</span>
                    <small>{String(entry.actor)} · {String(entry.created_at)}</small>
                  </li>
                ))}
                {dataState === "ready" && audit.length === 0 && <li className="empty-state">No audit events yet.</li>}
              </ul>
            </section>
          </div>
        )}
        {page === "Transactions" && <LedgerRegister customers={customers} suppliers={suppliers} />}
        {page === "Business Assistant" && <BusinessAssistant
          language={business.interface_language}
          recognitionLanguage={recognitionLanguage}
          onOpenHistory={() => setPage("History")}
        />}
      </main>
      <footer>ORBIT is a local demo. Records use fictional data and are not bank-verified.</footer>
    </div>
  );
}

function SummaryCards({
  summary,
  expanded = false,
  dataState,
}: {
  summary: Summary | null;
  expanded?: boolean;
  dataState: "loading" | "ready" | "error";
}) {
  if (!summary) {
    return (
      <div className="state-message">
        {dataState === "loading" ? "Loading business summary…" : "Business summary could not be loaded."}
      </div>
    );
  }
  const cards = [
    ["Sales · gross", summary.sales_total_paise],
    ["Purchases · gross", summary.purchase_total_paise],
    ["Expenses · gross", summary.expense_total_paise],
    ["Customer receivables", summary.customer_receivables_paise],
    ["Supplier payables", summary.supplier_payables_paise],
    ...(expanded ? [
      ["Customer advances", summary.customer_advances_paise],
      ["Supplier advances", summary.supplier_advances_paise],
      ["Customer unallocated", summary.customer_unallocated_paise],
      ["Supplier unallocated", summary.supplier_unallocated_paise],
    ] as Array<[string, number]> : []),
  ] as Array<[string, number]>;
  return <div className="summary-grid">{cards.map(([label, amount]) => (
    <article className="metric-card" key={label}>
      <span>{label}</span><strong>{money(amount)}</strong>
    </article>
  ))}</div>;
}

function ActivityList({
  items,
  state,
}: {
  items: Array<{ id: string; type: string; amount: number; date: string }>;
  state: "loading" | "ready" | "error";
}) {
  if (state !== "ready") {
    return <p className="state-message">{state === "loading" ? "Loading confirmed activity…" : "Recent activity could not be loaded."}</p>;
  }
  if (!items.length) return <p className="state-message">No confirmed activity yet. Start with the microphone above.</p>;
  return (
    <ul className="activity-list">
      {items.map((item) => (
        <li key={item.id}>
          <span className="activity-icon" aria-hidden="true">↗</span>
          <span className="activity-main"><strong>{item.type.replaceAll("_", " ")}</strong><small>{item.date}</small></span>
          <strong>{money(item.amount)}</strong>
        </li>
      ))}
    </ul>
  );
}

function EmptyRow({ colSpan, text }: { colSpan: number; text: string }) {
  return <tr><td className="empty-state" colSpan={colSpan}>{text}</td></tr>;
}
