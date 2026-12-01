import type { CategoryDelta } from "../api/types";
import { monthLabel } from "../lib/format";
import { fmtCents } from "../lib/money";

const spent = (rows: CategoryDelta[]) => rows.filter((r) => r.current_cents > 0);
/** Total of the positive category spend: the base for every share on the page. */
export const totalOf = (rows: CategoryDelta[]) => spent(rows).reduce((a, r) => a + r.current_cents, 0);
export const sharePct = (cents: number, total: number) => (total > 0 ? Math.round((cents / total) * 100) : 0);

// One plain sentence of the month's story: how much, over how many categories, and the biggest.
export function MonthSummary({ rows, month }: { rows: CategoryDelta[]; month: string }) {
  const used = spent(rows);
  const [top] = [...used].sort((a, b) => b.current_cents - a.current_cents);
  const total = totalOf(rows);
  if (!top) return <p className="panel-sub">{`No spending in ${monthLabel(month)}.`}</p>;
  const n = used.length;
  return (
    <div className="month-summary">
      <p>{`${fmtCents(total)} spent in ${monthLabel(month)} across ${String(n)} ${n === 1 ? "category" : "categories"}.`}</p>
      <p className="panel-sub">{`Most went to ${top.category}: ${fmtCents(top.current_cents)} (${String(sharePct(top.current_cents, total))}%).`}</p>
    </div>
  );
}
