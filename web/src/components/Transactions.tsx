import { useState } from "react";
import { postTransactionCategory } from "../api/client";
import { CATEGORIES, type Category, type Transaction } from "../api/types";
import { fmtCents } from "../lib/money";
import { Panel } from "./Panel";

// Every transaction in the month; the category is an editable dropdown that saves on change.
export function Transactions({
  rows,
  month,
  onChanged,
}: {
  rows: Transaction[];
  month: string;
  onChanged: (id: string, category: Category) => void;
}) {
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const change = async (t: Transaction, category: Category) => {
    setBusy(t.id);
    try {
      await postTransactionCategory(t.id, category);
      setMessage(`Saved ${t.description} as ${category}.`);
      onChanged(t.id, category);
    } catch {
      // Plain copy only: the error may carry status details (privacy).
      setMessage(`Couldn't update ${t.description}.`);
    }
    setBusy(null);
  };
  return (
    <Panel title="Transactions" swapKey={month}>
      <p className="panel-sub">
        {rows.length} in {month}. Change a category if it is wrong.
      </p>
      {rows.length > 0 ? (
        <div className="table-scroll">
          <table className="panel-table">
            <caption className="visually-hidden">{`Transactions, ${month}`}</caption>
            <thead>
              <tr>
                <th scope="col">Date</th>
                <th scope="col">Description</th>
                <th scope="col">Amount</th>
                <th scope="col">Category</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((t) => (
                <tr key={t.id}>
                  <td>{t.date}</td>
                  <th scope="row">{t.description}</th>
                  <td className="money">{fmtCents(t.amount_cents)}</td>
                  <td>
                    <select
                      className="cat-select"
                      aria-label={`Category of ${t.description} on ${t.date}`}
                      value={t.category}
                      disabled={busy === t.id}
                      onChange={(e) => {
                        void change(t, e.target.value as Category);
                      }}
                    >
                      {CATEGORIES.map((c) => (
                        <option key={c} value={c}>
                          {c}
                        </option>
                      ))}
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="notice">No transactions in {month}.</p>
      )}
      {/* Always mounted so screen readers announce each result. */}
      <p role="status" className="review-status">
        {message}
      </p>
    </Panel>
  );
}
