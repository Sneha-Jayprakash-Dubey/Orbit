import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import App from "./App";
import { api } from "./services/apiClient";
import type { Draft, Summary, Transaction } from "./types";

vi.mock("./services/apiClient", () => ({
  api: {
    me: vi.fn(),
    login: vi.fn(),
    logout: vi.fn(),
    register: vi.fn(),
    updateBusiness: vi.fn(),
    summary: vi.fn(),
    customers: vi.fn(),
    suppliers: vi.fn(),
    products: vi.fn(),
    transactions: vi.fn(),
    payments: vi.fn(),
    activeDrafts: vi.fn(),
    audit: vi.fn(),
    interpret: vi.fn(),
    createDraft: vi.fn(),
    updateDraft: vi.fn(),
    confirmDraft: vi.fn(),
    cancelDraft: vi.fn(),
    proposeAction: vi.fn(),
    confirmAction: vi.fn(),
    approveAction: vi.fn(),
    cancelAction: vi.fn(),
  },
}));

vi.mock("./services/voiceService", () => ({
  speak: vi.fn(),
  speakAfterVoiceDiscovery: vi.fn(async () => "unavailable" as const),
  getRecognitionConstructor: () => null,
}));

const emptySummary: Summary = {
  sales_total_paise: 0,
  purchase_total_paise: 0,
  expense_total_paise: 0,
  customer_receivables_paise: 0,
  supplier_payables_paise: 0,
  customer_advances_paise: 0,
  supplier_advances_paise: 0,
  customer_unallocated_paise: 0,
  supplier_unallocated_paise: 0,
};

const reviewedDraft: Draft = {
  id: "draft-1",
  intent: "SALE",
  fields: {
    customer_id: "cust-asha",
    amount_paise: 125000,
    total_paise: 125000,
    business_date: "2026-11-28",
    items: [],
  },
  status: "READY",
  version: 1,
  payload_hash: "sha256:draft",
  missing_fields: [],
};

const savedTransaction: Transaction = {
  id: "transaction-1",
  type: "SALE",
  customer_id: "cust-asha",
  supplier_id: null,
  total_paise: 125000,
  outstanding_paise: 125000,
  allocated_paise: 0,
  business_date: "2026-11-28",
  reversed: false,
  version: 1,
  items: [],
};

const apiMock = vi.mocked(api);

describe("App confirmation feedback", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    apiMock.me.mockResolvedValue({
      user: { id: "user-1", email: "owner@example.test" },
      business: {
        id: "business-1", name: "Test Business", business_type: "RETAIL",
        interface_language: "en", spoken_languages: ["en"], preferences: {},
      },
      membership: { role: "OWNER", permissions: ["*"] },
    });
    apiMock.summary.mockResolvedValue(emptySummary);
    apiMock.customers.mockResolvedValue([{ id: "cust-asha", name: "Asha Stores" }]);
    apiMock.suppliers.mockResolvedValue([]);
    apiMock.products.mockResolvedValue([]);
    apiMock.transactions.mockResolvedValue([]);
    apiMock.payments.mockResolvedValue([]);
    apiMock.activeDrafts.mockResolvedValue([]);
    apiMock.audit.mockResolvedValue([]);
    apiMock.interpret.mockResolvedValue({
      intent: "SALE",
      fields: reviewedDraft.fields,
      parse_status: "PARSED",
      field_resolution_status: "RESOLVED",
      missing_fields: [],
      ambiguities: [],
    });
    apiMock.createDraft.mockResolvedValue(reviewedDraft);
    apiMock.confirmDraft.mockResolvedValue({
      record: savedTransaction,
      audit_event_id: "audit-1",
    });
  });

  it("shows the microphone only on Home and removes Dashboard navigation", async () => {
    render(<App />);

    await waitFor(() => expect(screen.getByTestId("voice-mic-control")).toBeInTheDocument());
    expect(screen.queryByRole("button", { name: "Dashboard" })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Transactions" }));

    expect(screen.queryByTestId("voice-mic-control")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Dashboard" })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Home" }));
    expect(await screen.findByTestId("voice-mic-control")).toBeInTheDocument();
  });

  it("keeps commit success and reports a separate warning when refresh fails", async () => {
    apiMock.summary
      .mockResolvedValueOnce(emptySummary)
      .mockRejectedValueOnce(new Error("dashboard unavailable"));
    render(<App />);

    await waitFor(() => expect(apiMock.summary).toHaveBeenCalledTimes(1));
    fireEvent.change(screen.getByTestId("voice-command-input"), {
      target: { value: "sold Rs 1250 to Asha Stores on today" },
    });
    fireEvent.click(screen.getByTestId("voice-review-command"));
    await waitFor(() => expect(apiMock.interpret).toHaveBeenCalledOnce());
    await waitFor(() => expect(apiMock.createDraft).toHaveBeenCalledOnce());
    fireEvent.click(await screen.findByRole("button", { name: /confirm and save record/i }));

    expect(await screen.findByText(/record saved and confirmed by the backend/i)).toBeInTheDocument();
    expect(await screen.findByText(/record was saved, but the dashboard could not refresh/i)).toBeInTheDocument();
    expect(screen.queryByText(/could not confirm the draft/i)).not.toBeInTheDocument();
    expect(apiMock.confirmDraft).toHaveBeenCalledOnce();
  });

  it("keeps the pending draft and does not announce success when persistence fails", async () => {
    apiMock.confirmDraft.mockRejectedValue(new Error("database unavailable"));
    render(<App />);

    await waitFor(() => expect(apiMock.summary).toHaveBeenCalledTimes(1));
    fireEvent.change(screen.getByTestId("voice-command-input"), {
      target: { value: "sold Rs 1250 to Asha Stores on today" },
    });
    fireEvent.click(screen.getByTestId("voice-review-command"));
    await waitFor(() => expect(apiMock.interpret).toHaveBeenCalledOnce());
    await waitFor(() => expect(apiMock.createDraft).toHaveBeenCalledOnce());
    fireEvent.click(await screen.findByRole("button", { name: /confirm and save record/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/could not be saved/i);
    expect(screen.queryByText(/record saved and confirmed by the backend/i)).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /Goods sold/i })).toBeInTheDocument();
    expect(apiMock.confirmDraft).toHaveBeenCalledOnce();
  });

  it("offers a business-scoped saved draft for explicit resumption after reload", async () => {
    apiMock.activeDrafts.mockResolvedValue([reviewedDraft]);
    render(<App />);
    await waitFor(() => expect(apiMock.activeDrafts).toHaveBeenCalledOnce());
    fireEvent.click(await screen.findByRole("button", { name: "Resume" }));
    expect(await screen.findByRole("heading", { name: /Goods sold/i })).toBeInTheDocument();
    expect(screen.getByText(/draft resumed/i)).toBeInTheDocument();
  });

  it("keeps recognition and read-back language preferences separate", async () => {
    apiMock.me.mockResolvedValue({
      user: { id: "user-1", email: "owner@example.test" },
      business: {
        id: "business-1", name: "Test Business", business_type: "RETAIL",
        interface_language: "gu", spoken_languages: ["gu"],
        preferences: { recognition_language: "hi", speech_language: "en" },
      },
      membership: { role: "OWNER", permissions: ["*"] },
    });
    apiMock.updateBusiness.mockResolvedValue({
      id: "business-1", name: "Test Business", business_type: "RETAIL",
      interface_language: "gu", spoken_languages: ["gu"],
      preferences: { recognition_language: "hi", speech_language: "gu" },
    });
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Settings" }));
    expect(screen.getByLabelText("Recognition language")).toHaveValue("hi");
    expect(screen.getByLabelText("Read-back language")).toHaveValue("en");
    fireEvent.change(screen.getByLabelText("Read-back language"), { target: { value: "gu" } });
    await waitFor(() => expect(apiMock.updateBusiness).toHaveBeenCalledWith({
      preferences: { recognition_language: "hi", speech_language: "gu" },
    }));
  });

  it("clears a proposed-product notice when the same interpretation then fails to create a draft", async () => {
    apiMock.interpret.mockResolvedValue({
      intent: "SALE", fields: reviewedDraft.fields, parse_status: "PARSED",
      field_resolution_status: "MISSING", missing_fields: [],
      ambiguities: [{ field: "product", reason: "unknown_product", candidate: "Sweet Box" }],
    });
    apiMock.createDraft.mockRejectedValue(new Error("draft rejected"));
    render(<App />);
    await waitFor(() => expect(screen.getByTestId("voice-command-input")).toBeInTheDocument());
    fireEvent.change(screen.getByTestId("voice-command-input"), {
      target: { value: "sold Rs 1250 to Asha Stores today" },
    });
    fireEvent.click(screen.getByTestId("voice-review-command"));
    expect(await screen.findByRole("alert")).toHaveTextContent(/could not be saved/i);
    expect(screen.queryByText(/Sweet Box.*not in the product list/i)).not.toBeInTheDocument();
  });

  it("applies a spoken Gujarati amount correction to the pending draft, then saves only after explicit voice confirmation", async () => {
    apiMock.me.mockResolvedValue({
      user: { id: "user-1", email: "owner@example.test" },
      business: { id: "business-1", name: "Test Business", business_type: "RETAIL", interface_language: "gu", spoken_languages: ["gu"], preferences: { recognition_language: "gu" } },
      membership: { role: "OWNER", permissions: ["*"] },
    });
    apiMock.updateDraft.mockImplementation(async (_draft, fields) => ({ ...reviewedDraft, fields }));
    render(<App />);
    await waitFor(() => expect(screen.getByTestId("voice-command-input")).toBeInTheDocument());
    const command = screen.getByTestId("voice-command-input");
    fireEvent.change(command, { target: { value: "આશા સ્ટોર્સને ૧૨૦૦ રૂપિયાનો માલ વેચ્યો" } });
    fireEvent.click(screen.getByTestId("voice-review-command"));
    await waitFor(() => expect(apiMock.interpret).toHaveBeenCalledOnce());
    await waitFor(() => expect(apiMock.createDraft).toHaveBeenCalledOnce());

    fireEvent.change(command, { target: { value: "રકમ ખોટી છે" } });
    fireEvent.click(screen.getByTestId("voice-review-command"));
    await waitFor(() => expect(screen.getByText("થોડી વધુ માહિતી આપો.")).toBeInTheDocument());
    expect(apiMock.updateDraft).not.toHaveBeenCalled();

    fireEvent.change(command, { target: { value: "૧૫૦૦" } });
    fireEvent.click(screen.getByTestId("voice-review-command"));
    await waitFor(() => expect(apiMock.updateDraft).toHaveBeenCalledOnce());
    expect(apiMock.updateDraft.mock.calls[0][1].amount_paise).toBe(150000);
    expect(apiMock.confirmDraft).not.toHaveBeenCalled();

    fireEvent.change(command, { target: { value: "payment 700 rupees mila" } });
    fireEvent.click(screen.getByTestId("voice-review-command"));
    await waitFor(() => expect(apiMock.updateDraft).toHaveBeenCalledTimes(2));
    expect(apiMock.updateDraft.mock.calls[1][1].payment_received_paise).toBe(70000);
    expect(apiMock.updateDraft.mock.calls[1][1].total_paise).toBe(150000);
    expect(apiMock.confirmDraft).not.toHaveBeenCalled();

    fireEvent.change(command, { target: { value: "હા, સાચું છે." } });
    fireEvent.click(screen.getByTestId("voice-review-command"));
    await waitFor(() => expect(apiMock.confirmDraft).toHaveBeenCalledOnce());
  });

  it("does not create a draft from an invalid parsed amount", async () => {
    apiMock.interpret.mockResolvedValue({
      intent: "SALE",
      fields: { ...reviewedDraft.fields, total_paise: undefined, amount_paise: undefined, invalid_amount: true },
      parse_status: "PARTIAL",
      field_resolution_status: "AMBIGUOUS",
      missing_fields: ["amount_paise"],
      ambiguities: [{ field: "amount_paise", reason: "invalid_amount" }],
    });
    render(<App />);
    await waitFor(() => expect(screen.getByTestId("voice-command-input")).toBeInTheDocument());
    fireEvent.change(screen.getByTestId("voice-command-input"), {
      target: { value: "sold Rs 10.001 to Asha Stores on today" },
    });
    fireEvent.click(screen.getByTestId("voice-review-command"));

    expect(await screen.findByRole("alert")).toHaveTextContent(/try again/i);
    expect(apiMock.createDraft).not.toHaveBeenCalled();
  });

  it("creates an incomplete draft for review when an item names a new product", async () => {
    apiMock.interpret.mockResolvedValue({
      intent: "SALE",
      fields: {
        customer_id: "cust-asha",
        business_date: "2026-11-28",
        items: [],
        proposed_product: { name: "turmeric", unit_label: "kg" },
      },
      parse_status: "PARTIAL",
      field_resolution_status: "AMBIGUOUS",
      missing_fields: ["product_id", "amount_paise"],
      ambiguities: [{
        field: "product_id",
        reason: "unknown_product",
        candidate: "turmeric",
      }],
    });
    render(<App />);
    await waitFor(() => expect(screen.getByTestId("voice-command-input")).toBeInTheDocument());
    fireEvent.change(screen.getByTestId("voice-command-input"), {
      target: { value: "Sold 2 kg turmeric at Rs 200 each to Asha Stores today." },
    });
    fireEvent.click(screen.getByTestId("voice-review-command"));

    expect(await screen.findByRole("status")).toHaveTextContent(/check the details/i);
    expect(apiMock.createDraft).toHaveBeenCalledOnce();
  });

  it("reports unsupported language as a failure instead of a successful interpretation", async () => {
    apiMock.interpret.mockResolvedValue({
      intent: null,
      fields: { items: [] },
      parse_status: "UNSUPPORTED",
      field_resolution_status: "MISSING",
      missing_fields: ["intent"],
      ambiguities: [{ field: "intent", reason: "unsupported_language" }],
    });
    render(<App />);
    await waitFor(() => expect(screen.getByTestId("voice-command-input")).toBeInTheDocument());
    fireEvent.change(screen.getByTestId("voice-command-input"), {
      target: { value: "आज Asha Stores से पैसे आए" },
    });
    fireEvent.click(screen.getByTestId("voice-review-command"));

    expect(await screen.findByRole("alert")).toHaveTextContent(/could not understand that/i);
    expect(await screen.findByRole("status")).toHaveTextContent(/could not identify the transaction/i);
    expect(apiMock.createDraft).not.toHaveBeenCalled();
  });
});
