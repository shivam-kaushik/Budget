import { useRef, useState } from "react";
import { postReview } from "../api/client";
import { CATEGORIES, type Category, type ReviewItem } from "../api/types";
import { Panel } from "./Panel";

const CHOICES = CATEGORIES.filter((c) => c !== "Uncategorized");

function Row({
  item,
  onResult,
  onApplied,
}: {
  item: ReviewItem;
  onResult: (message: string, done?: boolean) => void;
  onApplied: () => void;
}) {
  const [choice, setChoice] = useState<Category | "">("");
  const [busy, setBusy] = useState(false);
  const apply = async (category: Category) => {
    setBusy(true);
    try {
      const { updated } = await postReview(item.merchant, category);
      onResult(`Updated ${String(updated)} transaction${updated === 1 ? "" : "s"}`, true);
      // Stay disabled: the refetched queue replaces this row, so it can't be applied twice.
      onApplied();
    } catch {
      // Never show the error itself: it may carry status details (privacy, plain copy).
      onResult(`Couldn't update ${item.merchant}.`);
      setBusy(false);
    }
  };
  return (
    <li className="review-row">
      <span className="review-merchant">
        <span>{item.merchant}</span>
        <span className="panel-sub">
          {String(item.count)} transaction{item.count === 1 ? "" : "s"}
        </span>
      </span>
      <select
        aria-label={`Category for ${item.merchant}`}
        value={choice}
        onChange={(e) => {
          setChoice(e.target.value as Category);
        }}
      >
        <option value="" disabled>
          Choose a category
        </option>
        {CHOICES.map((c) => (
          <option key={c} value={c}>
            {c}
          </option>
        ))}
      </select>
      <button
        type="button"
        className="btn"
        aria-label={`Apply category to ${item.merchant}`}
        disabled={busy}
        onClick={() => {
          if (choice === "") onResult(`Choose a category for ${item.merchant} first.`);
          else void apply(choice);
        }}
      >
        Apply
      </button>
    </li>
  );
}

export function ReviewQueue({ items, onApplied }: { items: ReviewItem[]; onApplied: () => void }) {
  const [message, setMessage] = useState("");
  const status = useRef<HTMLParagraphElement>(null);
  const onResult = (text: string, done = false) => {
    setMessage(text);
    // The applied row leaves the queue on refetch; keep focus on the result instead of losing it.
    if (done) status.current?.focus();
  };
  return (
    <Panel title="Review">
      {items.length > 0 ? (
        <ul className="review-list">
          {items.map((item) => (
            <Row key={item.merchant} item={item} onResult={onResult} onApplied={onApplied} />
          ))}
        </ul>
      ) : (
        <p className="notice">Nothing to review. Every merchant has a category.</p>
      )}
      {/* Always mounted so screen readers announce each result. */}
      <p role="status" className="review-status" ref={status} tabIndex={-1}>
        {message}
      </p>
    </Panel>
  );
}
