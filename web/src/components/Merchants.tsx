import type { Category, MerchantRow } from "../api/types";
import { fmtCents } from "../lib/money";
import { Panel } from "./Panel";

// Merchants for the month, filtered by the category picked on a tower or in the category table.
export function Merchants({
  rows,
  month,
  category,
  onShowAll,
}: {
  rows: MerchantRow[];
  month: string;
  category: Category | null;
  onShowAll: () => void;
}) {
  const caption = category
    ? `Merchants in ${category}, ${month}`
    : `Merchants, all categories, ${month}`;
  return (
    <Panel title="Merchants" swapKey={`${month}/${category ?? ""}`}>
      <div className="panel-bar">
        <p className="panel-sub">{category ?? "All categories"}</p>
        {category && (
          <button type="button" className="btn" onClick={onShowAll}>
            Show all categories
          </button>
        )}
      </div>
      {rows.length > 0 ? (
        <table className="panel-table">
          <caption className="visually-hidden">{caption}</caption>
          <thead>
            <tr>
              <th scope="col">Merchant</th>
              <th scope="col">Charges</th>
              <th scope="col">Amount</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.merchant}>
                <th scope="row">{r.merchant}</th>
                <td className="money">{r.count}</td>
                <td className="money">{fmtCents(r.total_cents)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p className="notice">
          {category ? `No ${category} merchants in ${month}.` : `No merchants in ${month}.`}
        </p>
      )}
    </Panel>
  );
}
