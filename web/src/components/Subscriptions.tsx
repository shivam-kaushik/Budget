import type { Subscription } from "../api/types";
import { fmtCents } from "../lib/money";
import { Panel } from "./Panel";

export function Subscriptions({ rows }: { rows: Subscription[] }) {
  return (
    <Panel title="Subscriptions">
      {rows.length > 0 ? (
        <table className="panel-table">
          <caption className="visually-hidden">Recurring charges</caption>
          <thead>
            <tr>
              <th scope="col">Merchant</th>
              <th scope="col">Typical</th>
              <th scope="col">Cadence</th>
              <th scope="col">Last charge</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.merchant}>
                <th scope="row">{r.merchant}</th>
                <td className="money">{fmtCents(r.typical_cents)}</td>
                <td>{r.cadence}</td>
                <td className="figure">{r.last_date}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p className="notice">No recurring charges found.</p>
      )}
    </Panel>
  );
}
