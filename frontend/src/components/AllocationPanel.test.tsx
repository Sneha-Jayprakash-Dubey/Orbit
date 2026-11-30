import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import AllocationPanel from "./AllocationPanel";

describe("AllocationPanel exact amounts", () => {
  it("does not submit malformed or over-precision allocation input", () => {
    const onAllocate = vi.fn(async () => undefined);
    render(
      <AllocationPanel
        payment={{
          id: "payment-1",
          type: "CUSTOMER_RECEIPT",
          customer_id: "customer-1",
          supplier_id: null,
          amount_paise: 50000,
          allocated_paise: 0,
          unallocated_paise: 50000,
          unallocated_classification: "UNALLOCATED",
          business_date: "2026-11-28",
          reversed: false,
          version: 1,
        }}
        transactions={[{
          id: "sale-1",
          type: "SALE",
          customer_id: "customer-1",
          supplier_id: null,
          total_paise: 50000,
          outstanding_paise: 50000,
          allocated_paise: 0,
          business_date: "2026-11-28",
          reversed: false,
          version: 1,
        }]}
        busy={false}
        onAllocate={onAllocate}
        onRelease={vi.fn(async () => undefined)}
        onClose={vi.fn()}
      />,
    );

    fireEvent.change(screen.getByLabelText(/amount to allocate/i), { target: { value: "10.001" } });
    fireEvent.click(screen.getByRole("button", { name: /propose allocation/i }));
    expect(onAllocate).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent(/no more than two decimal places/i);
  });
});
