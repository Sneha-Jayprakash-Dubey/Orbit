import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import DraftReview from "./DraftReview";
import type { Draft, DraftFields } from "../types";
import { voiceText } from "../services/voiceCopy";

const baseDraft: Draft = {
  id: "draft-one",
  intent: "SALE",
  fields: {
    customer_id: "cust-1",
    amount_paise: 12500,
    total_paise: 12500,
    business_date: "2026-11-28",
    items: [],
  },
  status: "READY",
  version: 1,
  payload_hash: "sha256:example",
  missing_fields: [],
};

const props = {
  customers: [{ id: "cust-1", name: "Asha Stores" }],
  suppliers: [{ id: "supp-1", name: "North Supply" }],
  products: [],
  busy: false,
  onSave: vi.fn(async () => undefined),
  onConfirm: vi.fn(async () => undefined),
  onCancel: vi.fn(async () => undefined),
};

describe("DraftReview", () => {
  it("does not enable confirmation when required details are missing", () => {
    render(<DraftReview {...props} draft={{
      ...baseDraft,
      fields: { ...baseDraft.fields, customer_id: undefined },
      status: "INCOMPLETE",
      missing_fields: ["customer_id"],
    }} />);
    expect(screen.getByRole("button", { name: /confirm and save record/i })).toBeDisabled();
    expect(screen.getByText(/complete the remaining details/i)).toBeInTheDocument();
    expect(screen.queryByText(/customer_id/)).not.toBeInTheDocument();
  });

  it("explains that a purchase without a supplier cannot be confirmed", () => {
    render(<DraftReview {...props} draft={{
      ...baseDraft,
      intent: "PURCHASE",
      fields: {
        amount_paise: 15000,
        total_paise: 15000,
        description: "milk",
        business_date: "2026-11-30",
      },
      status: "INCOMPLETE",
      missing_fields: ["supplier_id", "purchase_payment_confirmed", "payment_made_paise"],
    }} />);

    expect(screen.getByText(/choose the supplier for this purchase below/i)).toBeInTheDocument();
    expect(screen.getByText("milk")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /confirm and save record/i })).toBeDisabled();
  });

  it("choosing an existing customer clears the unresolved proposed name", () => {
    const onSave = vi.fn(async (_fields: DraftFields) => undefined);
    const receipt: Draft = {
      ...baseDraft,
      intent: "CUSTOMER_RECEIPT",
      fields: {
        proposed_customer: { name: "Asha Chor" },
        amount_paise: 102000,
        business_date: "2026-11-29",
      },
      status: "INCOMPLETE",
      missing_fields: ["customer_id"],
    };
    render(<DraftReview {...props} onSave={onSave} draft={receipt} />);
    fireEvent.change(screen.getByLabelText("Customer"), { target: { value: "cust-1" } });
    fireEvent.click(screen.getByRole("button", { name: /save draft changes/i }));
    expect(onSave).toHaveBeenCalledOnce();
    const saved = onSave.mock.calls[0][0];
    expect(saved.customer_id).toBe("cust-1");
    expect(saved).not.toHaveProperty("proposed_customer");
  });

  it("shows the extracted counterparty candidate without treating it as a database match", () => {
    render(<DraftReview
      draft={{
        ...baseDraft,
        fields: {
          ...baseDraft.fields,
          customer_id: undefined,
          counterparty_candidate: { name: "Asha Store", entity_type: "CUSTOMER", matches: [] },
        },
        status: "INCOMPLETE",
        missing_fields: ["customer_id"],
      }}
      {...props}
    />);
    expect(screen.getByText(/heard “Asha Store”/i)).toBeInTheDocument();
    expect(screen.getByText("Asha Store")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /confirm and save record/i })).toBeDisabled();
  });

  it.each(["hi", "gu"])("explains receipt allocation in the selected language (%s)", (language) => {
    const receipt: Draft = {
      ...baseDraft,
      intent: "CUSTOMER_RECEIPT",
      fields: {
        customer_id: "cust-1",
        amount_paise: 100000,
        business_date: "2026-11-29",
        unallocated_classification: undefined,
      },
      status: "INCOMPLETE",
      missing_fields: ["unallocated_classification"],
    };
    render(<DraftReview {...props} language={language} draft={receipt} />);
    expect(screen.getByText(voiceText(language, "allocationQuestion"))).toBeInTheDocument();
    expect(screen.getByRole("option", { name: voiceText(language, "advance") })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: voiceText(language, "unallocated") })).toBeInTheDocument();
    expect(screen.queryByText(/unallocated_classification/i)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /confirm and save record/i })).toBeDisabled();
  });

  it("requires edited details to be saved before confirmation", () => {
    const onSave = vi.fn(async () => undefined);
    render(<DraftReview {...props} onSave={onSave} draft={baseDraft} />);
    const dateInput = screen.getByLabelText(/business date/i);
    expect(dateInput).toHaveValue("2026-11-28");
    fireEvent.change(dateInput, { target: { value: "2026-11-29" } });
    expect(screen.getByRole("button", { name: /confirm and save record/i })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: /save draft changes/i }));
    expect(onSave).toHaveBeenCalledWith(expect.objectContaining({ business_date: "2026-11-29" }));
    expect(screen.getByText(/save your edits first/i)).toBeInTheDocument();
  });

  it("keeps confirmation and cancellation controls for the reviewed draft", () => {
    render(<DraftReview {...props} draft={baseDraft} />);
    fireEvent.click(screen.getByRole("button", { name: /confirm and save record/i }));
    fireEvent.click(screen.getByRole("button", { name: /cancel draft/i }));
    expect(props.onConfirm).toHaveBeenCalledOnce();
    expect(props.onCancel).toHaveBeenCalledOnce();
  });

  it("shows and preserves an explicit total and quantity without inventing a unit price", () => {
    const onSave = vi.fn(async () => undefined);
    const draft: Draft = {
      ...baseDraft,
      fields: {
        business_date: "2026-11-28",
        total_paise: 120000,
        amount_paise: 120000,
        items: [],
        proposed_product: {
          name: "kaju katli",
          unit_label: "kg",
          quantity_milli: 2000,
          line_total_paise: 120000,
        },
      },
    };
    render(<DraftReview {...props} onSave={onSave} draft={draft} />);
    expect(screen.getByText(/2(?:\.000)? kg kaju katli.*unit price not stated/i)).toBeInTheDocument();
    expect(screen.getByText(/unit price was not stated and has not been inferred/i)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Quantity"), { target: { value: "2.5" } });
    fireEvent.click(screen.getByRole("button", { name: /save draft changes/i }));
    expect(onSave).toHaveBeenCalledWith(expect.objectContaining({
      total_paise: 120000,
      amount_paise: 120000,
      proposed_product: expect.objectContaining({
        name: "kaju katli",
        unit_label: "kg",
        quantity_milli: 2500,
        line_total_paise: 120000,
      }),
    }));
  });

  it("blocks confirmation for unresolved item-total conflicts and preserves both totals", () => {
    const conflictDraft: Draft = {
      ...baseDraft,
      fields: {
        customer_id: "cust-1",
        business_date: "2026-11-28",
        total_paise: 2000,
        stated_total_paise: 2500,
        items: [{
          product_id: "rice",
          quantity_milli: 2000,
          unit_price_paise: 1000,
          line_total_paise: 2000,
        }],
      },
      status: "INCOMPLETE",
      missing_fields: ["resolve_item_total"],
    };
    const onSave = vi.fn(async () => undefined);
    render(
      <DraftReview
        {...props}
        onSave={onSave}
        products={[{ id: "rice", name: "rice", unit_label: "kg", stock_milli: 0, has_stock_data: false }]}
        draft={conflictDraft}
      />,
    );
    expect(screen.getByText(/stated transaction total:/i)).toHaveTextContent("₹25.00");
    expect(screen.getByText(/stated transaction total:/i)).toHaveTextContent("₹20.00");
    expect(screen.getByRole("button", { name: /confirm and save record/i })).toBeDisabled();
    fireEvent.change(screen.getByLabelText(/resolve the difference/i), {
      target: { value: "USE_ITEM_TOTAL" },
    });
    fireEvent.click(screen.getByRole("button", { name: /save draft changes/i }));
    expect(onSave).toHaveBeenCalledWith(expect.objectContaining({
      stated_total_paise: 2500,
      item_total_resolution: "USE_ITEM_TOTAL",
    }));
  });

  it("recalculates items before allowing a stated total to resolve the conflict", () => {
    const conflictDraft: Draft = {
      ...baseDraft,
      fields: {
        customer_id: "cust-1",
        business_date: "2026-11-28",
        total_paise: 2000,
        stated_total_paise: 2500,
        items: [{
          product_id: "rice",
          quantity_milli: 2000,
          unit_price_paise: 1000,
          line_total_paise: 2000,
        }],
      },
      status: "INCOMPLETE",
      version: 1,
      missing_fields: ["resolve_item_total"],
    };
    const onSave = vi.fn(async () => undefined);
    render(
      <DraftReview
        {...props}
        onSave={onSave}
        products={[{ id: "rice", name: "rice", unit_label: "kg", stock_milli: 0, has_stock_data: false }]}
        draft={conflictDraft}
      />,
    );
    fireEvent.change(screen.getByLabelText(/resolve the difference/i), {
      target: { value: "USE_STATED_TOTAL" },
    });
    expect(screen.getByText(/adjust quantity or unit price until the calculated total equals/i)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Quantity"), { target: { value: "2.5" } });
    fireEvent.click(screen.getByRole("button", { name: /save draft changes/i }));
    expect(onSave).toHaveBeenCalledWith(expect.objectContaining({
      total_paise: 2500,
      item_total_resolution: "USE_STATED_TOTAL",
      items: [expect.objectContaining({ quantity_milli: 2500, line_total_paise: 2500 })],
    }));
  });

  it("rejects excess decimal precision instead of rounding an edited amount", () => {
    render(<DraftReview {...props} draft={baseDraft} />);
    const amount = screen.getByLabelText(/transaction amount/i);
    fireEvent.change(amount, { target: { value: "1.001" } });
    expect(amount).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByText(/no more than two decimal places/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /confirm and save record/i })).toBeDisabled();
  });

  it("asks in ordinary language whether a sale was paid before confirming", () => {
    const draft: Draft = {
      ...baseDraft,
      fields: { ...baseDraft.fields, sale_payment_confirmed: undefined, payment_received_paise: undefined },
      status: "INCOMPLETE",
      missing_fields: ["sale_payment_confirmed", "payment_received_paise"],
    };
    render(<DraftReview {...props} draft={draft} />);
    expect(screen.getByLabelText("Did the customer pay?")).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Some of it" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /confirm and save record/i })).toBeDisabled();
    expect(screen.getByLabelText("Transaction summary")).toHaveTextContent(/Please say whether the customer paid/i);
  });

  it("keeps customer advance choices out of supplier payment follow-ups", () => {
    const payment: Draft = {
      ...baseDraft,
      intent: "SUPPLIER_PAYMENT",
      fields: { supplier_id: "supp-1", amount_paise: 50000, business_date: "2026-11-30" },
      status: "INCOMPLETE",
      missing_fields: ["unallocated_classification"],
    };
    render(<DraftReview {...props} draft={payment} />);
    expect(screen.getByText(voiceText("en", "supplierAllocationQuestion"))).toBeInTheDocument();
    expect(screen.getByRole("option", { name: voiceText("en", "supplierAdvance") })).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: voiceText("en", "advance") })).not.toBeInTheDocument();
    expect(screen.queryByText(/customer/i)).not.toBeInTheDocument();
  });

  it("shows the selected language's ordinary transaction words", () => {
    render(<DraftReview {...props} language="gu" draft={{ ...baseDraft, fields: { ...baseDraft.fields, sale_payment_confirmed: true, payment_received_paise: 0 } }} />);
    expect(screen.getByRole("heading", { name: "\u0ab8\u0abe\u0aae\u0abe\u0aa8 \u0ab5\u0ac7\u0a9a\u0acd\u0aaf\u0acb" })).toBeInTheDocument();
  });

});
