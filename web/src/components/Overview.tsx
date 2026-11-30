import type { Overview as OverviewData } from "../api/types";
import { palette } from "../design/palette";
import type { ThemeName } from "../design/tokens";
import { monthLabel } from "../lib/format";
import { fmtCents } from "../lib/money";
import { Icon } from "./Icon";

// Direction is carried by an arrow and a word, never by colour alone (DESIGN §2.1).
function VsAverage({ pct }: { pct: number | null }) {
  if (pct === null || pct === 0)
    return (
      <span className="delta delta-none" data-testid="vs-average">
        {pct === null ? "No average yet" : "Same as your average"}
      </span>
    );
  const over = pct > 0;
  return (
    <span className={`delta ${over ? "delta-over" : "delta-under"}`} data-testid="vs-average">
      <Icon name={over ? "up" : "down"} size={13} />
      <span className="visually-hidden">{over ? "up " : "down "}</span>
      {String(Math.abs(pct))}% vs average
    </span>
  );
}

export function Overview({ data, theme }: { data: OverviewData; theme: ThemeName }) {
  const label = monthLabel(data.month);
  if (data.by_category.length === 0)
    return (
      <section className="panel hero" aria-label={`Spending in ${label}`}>
        <p className="notice">Nothing spent in {label}.</p>
      </section>
    );
  const parts = data.by_category.filter((r) => r.current_cents > 0);
  const sum = parts.reduce((a, r) => a + r.current_cents, 0);
  const pct = (cents: number) => Math.round((cents / sum) * 100);
  const summary = parts.map((r) => `${r.category} ${String(pct(r.current_cents))}%`).join(", ");
  return (
    <section className="panel hero" aria-label={`Spending in ${label}`}>
      <div className="hero-main">
        <p className="hero-label">Spent in {label}</p>
        <p className="hero-value">{fmtCents(data.total_cents)}</p>
        <VsAverage pct={data.vs_baseline_pct} />
      </div>
      {parts.length > 0 && (
        <div className="hero-share">
          <div className="share" role="img" aria-label={`Share of spending: ${summary}`}>
            {parts.map((r) => (
              <span
                key={r.category}
                style={{ flexGrow: r.current_cents, background: palette[r.category][theme] }}
              />
            ))}
          </div>
          <ul className="share-legend">
            {parts.slice(0, 3).map((r) => (
              <li key={r.category}>
                <span className="swatch" aria-hidden="true" style={{ background: palette[r.category][theme] }} />
                {r.category} <span className="figure">{pct(r.current_cents)}%</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
