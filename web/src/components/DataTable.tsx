import type { CategoryDelta } from "../api/types";
import type { Category, ThemeName } from "../design/tokens";
import { fmtCents } from "../lib/money";
import { palette } from "../scene/palette";

function Delta({ pct }: { pct: number | null }) {
  if (pct === null) return <>—</>;
  if (pct === 0) return <>0%</>;
  const over = pct > 0;
  return (
    <span className={over ? "delta-over" : "delta-under"}>
      <span aria-hidden="true">{over ? "▲ " : "▼ "}</span>
      <span>{over ? `+${String(pct)}%` : `${String(pct)}%`}</span>
    </span>
  );
}

// The accessible equivalent of the 3D city: always rendered; visually hidden (still in the
// accessibility tree, and shown again while it holds keyboard focus) when the scene is up.
export function DataTable({
  rows,
  caption,
  onSelect,
  onFocusRow,
  theme,
  visuallyHidden,
  selected = null,
}: {
  rows: CategoryDelta[];
  caption: string;
  onSelect: (c: Category) => void;
  /** Keyboard focus on a row lights its tower, like pointer hover (DESIGN §5.5). */
  onFocusRow: (c: Category | null) => void;
  theme: ThemeName;
  visuallyHidden: boolean;
  selected?: Category | null;
}) {
  return (
    <table className={visuallyHidden ? "data-table visually-hidden" : "data-table"}>
      <caption>{caption}</caption>
      <thead>
        <tr>
          <th scope="col">Category</th>
          <th scope="col">Amount</th>
          <th scope="col">vs average</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.category}>
            <th scope="row">
              <button
                type="button"
                aria-label={`Show merchants for ${r.category}`}
                aria-pressed={selected === r.category}
                onClick={() => {
                  onSelect(r.category);
                }}
                onFocus={() => {
                  onFocusRow(r.category);
                }}
                onBlur={() => {
                  onFocusRow(null);
                }}
              >
                <span
                  className="swatch"
                  aria-hidden="true"
                  style={{ background: palette[r.category][theme] }}
                />
                {r.category}
              </button>
            </th>
            <td className="money">{fmtCents(r.current_cents)}</td>
            <td className="money">
              <Delta pct={r.delta_pct} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
