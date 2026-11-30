import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import BusinessAssistant from "./BusinessAssistant";

const { askBusiness } = vi.hoisted(() => ({ askBusiness: vi.fn() }));
vi.mock("../services/apiClient", () => ({ api: { askBusiness: (...args: unknown[]) => askBusiness(...args) } }));

describe("BusinessAssistant", () => {
  beforeEach(() => askBusiness.mockReset());

  it("shows backend balance evidence in the selected display language and opens history", async () => {
    askBusiness.mockResolvedValue({
      status: "ANSWERED", answer: { total_paise: 350000, record_count: 1, metric: "customer_receivables" },
      date_range: { from: "ALL", to: "2026-11-30" },
      methodology: "Outstanding active sales after recorded payment allocations.",
      records: [{ id: "sale-12345678", type: "SALE", business_date: "2026-11-28",
        amount_paise: 350000, outstanding_paise: 350000, party_name: "Asha Stores" }],
    });
    const onOpenHistory = vi.fn();
    render(<BusinessAssistant language="hi" onOpenHistory={onOpenHistory} />);
    fireEvent.change(screen.getByLabelText("आपका सवाल"), { target: { value: "How much does Asha Stores owe me?" } });
    fireEvent.click(screen.getByRole("button", { name: "ORBIT से पूछें" }));
    await waitFor(() => expect(screen.getByText("₹3,500.00")).toBeInTheDocument());
    expect(screen.getByRole("listitem")).toHaveTextContent("Asha Stores");
    fireEvent.click(screen.getByRole("button", { name: "लेन-देन इतिहास खोलें" }));
    expect(onOpenHistory).toHaveBeenCalledOnce();
  });
});
