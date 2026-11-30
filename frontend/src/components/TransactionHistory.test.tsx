import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import TransactionHistory from "./TransactionHistory";

describe("TransactionHistory exact corrections", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("does not propose a correction with excess amount precision", () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(
      <TransactionHistory
        transactions={[{
          id: "sale-1",
          type: "SALE",
          customer_id: "customer-1",
          supplier_id: null,
          total_paise: 125,
          outstanding_paise: 125,
          allocated_paise: 0,
          business_date: "2026-11-28",
          reversed: false,
          version: 1,
          items: [],
        }]}
        products={[]}
        customers={[{ id: "customer-1", name: "Asha Stores" }]}
        suppliers={[]}
        busy={false}
        onPropose={vi.fn()}
      />,
    );
    expect(screen.getByText("Asha Stores")).toBeInTheDocument();
    fireEvent.click(screen.getAllByRole("button", { name: /propose correction/i })[0]);
    fireEvent.change(screen.getByLabelText(/replacement amount/i), { target: { value: "1.001" } });
    fireEvent.change(screen.getByLabelText(/correction reason/i), { target: { value: "Correction" } });
    fireEvent.click(screen.getByRole("button", { name: /create correction proposal/i }));
    expect(fetchMock).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent(/no more than two decimal places/i);
  });

  it("searches records and filters by type and business date", () => {
    const base = {
      customer_id: null,
      supplier_id: null,
      outstanding_paise: 5000,
      allocated_paise: 0,
      reversed: false,
      version: 1,
      items: [],
    };
    render(
      <TransactionHistory
        transactions={[
          { ...base, id: "sale-1", type: "SALE", total_paise: 5000, business_date: "2026-11-28", description: "Kaju Katli" },
          { ...base, id: "expense-1", type: "EXPENSE", total_paise: 1250, business_date: "2026-11-27", description: "Delivery" },
        ]}
        products={[]}
        customers={[]}
        suppliers={[]}
        busy={false}
        onPropose={vi.fn()}
      />,
    );
    expect(screen.getByText("Kaju Katli")).toBeInTheDocument();
    expect(screen.getByText("Delivery")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Search records"), { target: { value: "delivery" } });
    expect(screen.queryByText("Kaju Katli")).not.toBeInTheDocument();
    expect(screen.getByText("Delivery")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Search records"), { target: { value: "" } });
    fireEvent.change(screen.getByLabelText("Type"), { target: { value: "SALE" } });
    expect(screen.getByText("Kaju Katli")).toBeInTheDocument();
    expect(screen.queryByText("Delivery")).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Type"), { target: { value: "ALL" } });
    fireEvent.change(screen.getByLabelText("From date"), { target: { value: "2026-11-28" } });
    expect(screen.getByText("Kaju Katli")).toBeInTheDocument();
    expect(screen.queryByText("Delivery")).not.toBeInTheDocument();
  });

  it("proposes a payment correction with linked transaction versions", async () => {
    const action = { id: "action-1", kind: "CORRECT_PAYMENT", status: "PROPOSED" };
    const fetchMock = vi.fn(async (_input: RequestInfo | URL, _init?: RequestInit) => ({ ok: true, json: async () => action }));
    vi.stubGlobal("fetch", fetchMock);
    const onPropose = vi.fn();
    render(<TransactionHistory
      transactions={[{
        id: "sale-1", type: "SALE", customer_id: "customer-1", supplier_id: null,
        total_paise: 10000, outstanding_paise: 7000, allocated_paise: 3000,
        business_date: "2026-11-28", reversed: false, version: 2, items: [],
      }]}
      payments={[{
        id: "receipt-1", type: "CUSTOMER_RECEIPT", customer_id: "customer-1", supplier_id: null,
        amount_paise: 4000, allocated_paise: 3000, unallocated_paise: 1000,
        unallocated_classification: "UNALLOCATED", business_date: "2026-11-28", reversed: false,
        version: 3, allocations: [{ allocation_event_id: "allocation-1", transaction_id: "sale-1", amount_paise: 3000 }],
      }]}
      products={[]} customers={[{ id: "customer-1", name: "Asha Stores" }]} suppliers={[]}
      busy={false} onPropose={onPropose}
    />);
    fireEvent.click(screen.getAllByRole("button", { name: /propose correction/i })[0]);
    fireEvent.change(screen.getByLabelText(/replacement amount/i), { target: { value: "50.00" } });
    fireEvent.change(screen.getByLabelText(/correction reason/i), { target: { value: "Corrected amount" } });
    fireEvent.click(screen.getByRole("button", { name: /create correction proposal/i }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledOnce());
    const request = JSON.parse((fetchMock.mock.calls[0]?.[1] as RequestInit)?.body as string);
    expect(request.kind).toBe("CORRECT_PAYMENT");
    expect(request.target_versions).toEqual({ "receipt-1": 3, "sale-1": 2 });
    expect(onPropose).toHaveBeenCalledWith(action, expect.any(String));
  });
});
