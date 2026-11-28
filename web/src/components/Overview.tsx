import type { Overview as OverviewData } from "../api/types";
import { fmtCents } from "../lib/money";

// Direction is carried by an arrow glyph and a word, never by colour alone (DESIGN §2.1).
function VsAverage({ pct }: { pct: number | null }) {
  if (pct === null || pct === 0)
    return (
      <span className="hero-delta" data-testid="vs-average">
        {pct === null ? "No average yet" : "0% vs average"}
      </span>
    );
  const over = pct > 0;
  return (
    <span className={`hero-delta ${over ? "delta-over" : "delta-under"}`} data-testid="vs-average">
      <span aria-hidden="true">{over ? "▲ " : "▼ "}</span>
      <span className="visually-hidden">{over ? "up " : "down "}</span>
      {String(Math.abs(pct))}% vs average
    </span>
  );
}

export function Overview({ data }: { data: OverviewData }) {
  if (data.by_category.length === 0) return <p className="notice">Nothing spent in {data.month}.</p>;
  return (
    <div className="hero">
      <span className="hero-label">Spent in {data.month}</span>
      <span className="hero-value">{fmtCents(data.total_cents)}</span>
      <VsAverage pct={data.vs_baseline_pct} />
    </div>
  );
}
