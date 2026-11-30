import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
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

  it("offers Hindi questions and submits the selected question unchanged", async () => {
    askBusiness.mockResolvedValue({ status: "ANSWERED", answer: { total_paise: 0, record_count: 0 },
      date_range: { from: "2026-11-01", to: "2026-11-30" }, records: [] });
    render(<BusinessAssistant language="hi" />);
    const question = "\u0907\u0938 \u092e\u0939\u0940\u0928\u0947 \u092e\u0948\u0902\u0928\u0947 \u0915\u093f\u0924\u0928\u0940 \u092c\u093f\u0915\u094d\u0930\u0940 \u0915\u0940?";
    fireEvent.click(screen.getByRole("button", { name: question }));
    await waitFor(() => expect(askBusiness).toHaveBeenCalledWith(question));
  });

  it("uses the configured spoken language and fills the question without submitting it", async () => {
    const recognizer = {
      lang: "", interimResults: false,
      onresult: null as ((event: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal?: boolean }> }) => void) | null,
      onerror: null as ((event: { error: string }) => void) | null,
      onend: null as (() => void) | null,
      start: vi.fn(), stop: vi.fn(), abort: vi.fn(),
    };
    Object.defineProperty(window, "SpeechRecognition", { configurable: true, value: function FakeRecognition() { return recognizer; } });
    render(<BusinessAssistant language="en" recognitionLanguage="hi" />);
    fireEvent.click(screen.getByRole("button", { name: "Ask by voice" }));
    expect(recognizer.lang).toBe("hi-IN");
    expect(recognizer.start).toHaveBeenCalledOnce();
    const spokenQuestion = "\u0907\u0938 \u092e\u0939\u0940\u0928\u0947 \u092e\u0948\u0902\u0928\u0947 \u0915\u093f\u0924\u0928\u0940 \u092c\u093f\u0915\u094d\u0930\u0940 \u0915\u0940?";
    act(() => recognizer.onresult?.({ results: [[{ transcript: spokenQuestion }]] }));
    expect(screen.getByLabelText("Your question")).toHaveValue(spokenQuestion);
    expect(askBusiness).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Ask ORBIT" }));
    await waitFor(() => expect(askBusiness).toHaveBeenCalledWith(spokenQuestion));
  });

});
