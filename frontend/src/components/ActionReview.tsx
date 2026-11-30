import { useState } from "react";
import type { ProposedAction } from "../types";

interface Props {
  action: ProposedAction;
  beforeSummary: string;
  busy: boolean;
  onDestructiveConfirm: (phrase: string) => Promise<void>;
  onApprove: () => Promise<void>;
  onCancel: () => Promise<void>;
}

function isDestructive(action: ProposedAction) {
  return action.kind === "REVERSE_TRANSACTION" || action.kind === "REVERSE_PAYMENT";
}

function requiredPhrase(action: ProposedAction) {
  const recordId = String(action.payload.transaction_id ?? action.payload.payment_id ?? "");
  return `REVERSE ${recordId}`;
}

export default function ActionReview({
  action,
  beforeSummary,
  busy,
  onDestructiveConfirm,
  onApprove,
  onCancel,
}: Props) {
  const [phrase, setPhrase] = useState("");
  const destructive = isDestructive(action);
  return (
    <section className="card action-review" aria-labelledby="action-review-title">
      <p className="eyebrow">EXISTING RECORD ACTION</p>
      <h2 id="action-review-title">Review proposed {action.kind.replaceAll("_", " ").toLowerCase()}</h2>
      <p><strong>Current:</strong> {beforeSummary}</p>
      <p><strong>Proposed payload:</strong></p>
      <pre>{JSON.stringify(action.payload, null, 2)}</pre>
      <p><strong>Record versions:</strong> <code>{JSON.stringify(action.target_versions)}</code></p>
      {destructive && action.status === "PROPOSED" && (
        <div className="confirmation-box">
          <label>
            Separate destructive confirmation — type <code>{requiredPhrase(action)}</code>
            <input value={phrase} onChange={(event) => setPhrase(event.target.value)} />
          </label>
          <button
            className="button secondary"
            disabled={busy || phrase !== requiredPhrase(action)}
            onClick={() => void onDestructiveConfirm(phrase)}
          >
            Confirm destructive action
          </button>
        </div>
      )}
      <div className="review-actions">
        {(!destructive || action.status === "DESTRUCTIVE_CONFIRMED") && (
          <button className="button primary" disabled={busy} onClick={() => void onApprove()}>
            {destructive ? "Approve reversal" : "Approve proposed change"}
          </button>
        )}
        <button className="button text-button" disabled={busy} onClick={() => void onCancel()}>
          Cancel proposal
        </button>
      </div>
      {destructive && <p className="hint">Destructive confirmation and approval are separate steps.</p>}
    </section>
  );
}
