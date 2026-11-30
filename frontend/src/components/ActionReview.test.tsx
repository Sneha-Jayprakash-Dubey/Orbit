import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import ActionReview from "./ActionReview";
import type { ProposedAction } from "../types";

const reversal: ProposedAction = {
  id: "action-one",
  kind: "REVERSE_TRANSACTION",
  status: "PROPOSED",
  payload: { transaction_id: "txn-123", reason: "Entered in error" },
  payload_hash: "sha256:example",
  target_versions: { "txn-123": 3 },
};

describe("ActionReview", () => {
  it("requires destructive confirmation before exposing approval", () => {
    const onConfirm = vi.fn(async () => undefined);
    render(
      <ActionReview
        action={reversal}
        beforeSummary="SALE · ₹10.00"
        busy={false}
        onDestructiveConfirm={onConfirm}
        onApprove={vi.fn(async () => undefined)}
        onCancel={vi.fn(async () => undefined)}
      />,
    );
    expect(screen.queryByRole("button", { name: /approve reversal/i })).not.toBeInTheDocument();
    const phrase = screen.getByLabelText(/reverse txn-123/i);
    fireEvent.change(phrase, { target: { value: "REVERSE txn-123" } });
    fireEvent.click(screen.getByRole("button", { name: /confirm destructive action/i }));
    expect(onConfirm).toHaveBeenCalledWith("REVERSE txn-123");
  });
});
