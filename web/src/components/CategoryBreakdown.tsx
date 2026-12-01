import { motion as m } from "motion/react";
import type { CSSProperties } from "react";
import type { CategoryDelta } from "../api/types";
import { palette } from "../design/palette";
import { motion, type Category, type ThemeName } from "../design/tokens";
import { fmtCents } from "../lib/money";
import { Icon } from "./Icon";
import { sharePct, totalOf } from "./MonthSummary";

// Direction is carried by an arrow and a signed number, never by colour alone (DESIGN §2.1).
function Delta({ pct }: { pct: number | null }) {
  if (pct === null) return <span className="delta delta-none">New</span>;
  if (pct === 0) return <span className="delta delta-none">0%</span>;
  const over = pct > 0;
  return (
    <span className={over ? "delta delta-over" : "delta delta-under"}>
      <Icon name={over ? "up" : "down"} size={12} />
      {over ? `+${String(pct)}%` : `${String(pct)}%`}
    </span>
  );
}

// Ranked bars. A tick on each bar marks the 3-month average, so over/under reads at a glance.
export function CategoryBreakdown({
  rows,
  caption,
  onSelect,
  theme,
  selected,
}: {
  rows: CategoryDelta[];
  caption: string;
  onSelect: (c: Category) => void;
  theme: ThemeName;
  selected: Category | null;
}) {
  const max = Math.max(1, ...rows.flatMap((r) => [r.current_cents, r.baseline_cents]));
  const total = totalOf(rows);
  const grow = { duration: motion.barMs / 1000, ease: motion.panelEasing };
  return (
    <table className="breakdown">
      <caption className="visually-hidden">{caption}</caption>
      <thead className="visually-hidden">
        <tr>
          <th scope="col">Category</th>
          <th scope="col">Bar</th>
          <th scope="col">Amount</th>
          <th scope="col">Share</th>
          <th scope="col">vs average</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr
            key={r.category}
            className={selected === r.category ? "is-selected" : undefined}
            style={{ "--cat": palette[r.category][theme] } as CSSProperties}
          >
            <th scope="row">
              <button
                type="button"
                aria-label={`Show merchants for ${r.category}`}
                aria-pressed={selected === r.category}
                onClick={() => {
                  onSelect(r.category);
                }}
              >
                <span className="swatch" aria-hidden="true" style={{ background: palette[r.category][theme] }} />
                {r.category}
              </button>
            </th>
            <td className="bar-cell" aria-hidden="true">
              <div className="bar-track">
                <m.div
                  className="bar-fill"
                  style={{ background: palette[r.category][theme] }}
                  initial={false}
                  animate={{ scaleX: r.current_cents / max }}
                  transition={grow}
                />
                {r.baseline_cents > 0 && (
                  <span className="bar-avg" style={{ left: `${String((r.baseline_cents / max) * 100)}%` }} />
                )}
              </div>
            </td>
            <td className="money">{fmtCents(r.current_cents)}</td>
            <td className="share">{`${String(r.current_cents > 0 ? sharePct(r.current_cents, total) : 0)}%`}</td>
            <td className="delta-cell">
              <Delta pct={r.delta_pct} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
