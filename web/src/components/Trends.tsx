import { scaleBand, scaleLinear } from "d3-scale";
import { useId, useState } from "react";
import type { Category, Trends as TrendsData } from "../api/types";
import type { ThemeName } from "../design/tokens";
import { fmtCents } from "../lib/money";
import { palette } from "../scene/palette";
import { Panel } from "./Panel";

export interface Segment {
  category: Category;
  cents: number;
  y: number;
  height: number;
}
export interface Bar {
  month: string;
  x: number;
  width: number;
  /** Sum of the drawn (non-negative) segments. */
  total: number;
  segments: Segment[];
}

const W = 720;
const H = 200;
const LABEL_BAND = 24;
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
// "2026-07" -> "Jul 26"; the scrubber and the table keep the full month.
const shortMonth = (m: string) => `${MON[Number(m.slice(5, 7)) - 1] as string} ${m.slice(2, 4)}`;
const clamp = (v: number) => Math.max(0, v);
/** A series' cents for month index `i`; a short series counts as 0. */
const at = (s: TrendsData["series"][number], i: number) => s.values_cents[i] ?? 0;

/** Pure bar geometry: segment height is proportional to cents; segments stack from the baseline. */
export function stackBars(data: TrendsData, width: number, height: number): Bar[] {
  // shortcut: a net refund (negative cents) draws as 0 height; the data table shows the real value.
  const totals = data.months.map((_, i) => data.series.reduce((a, s) => a + clamp(at(s, i)), 0));
  const x = scaleBand(data.months, [0, width]).padding(0.3);
  const y = scaleLinear([0, Math.max(0, ...totals) || 1], [0, height]);
  return data.months.map((month, i) => {
    let top = height;
    const segments = data.series.map((s) => {
      const cents = at(s, i);
      const h = y(clamp(cents));
      top -= h;
      return { category: s.category, cents, y: top, height: h };
    });
    return { month, x: x(month) as number, width: x.bandwidth(), total: totals[i] as number, segments };
  });
}

const plural = (n: number, one: string, many: string) => `${String(n)} ${n === 1 ? one : many}`;

export function Trends({ data, theme }: { data: TrendsData; theme: ThemeName }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  if (data.months.length === 0)
    return (
      <Panel title="Trends" wide>
        <p className="notice">No monthly history yet.</p>
      </Panel>
    );
  const bars = stackBars(data, W, H);
  const raw = data.months.map((month, i) => ({
    month,
    total: data.series.reduce((a, s) => a + at(s, i), 0),
  }));
  const top = raw.reduce((a, b) => (b.total > a.total ? b : a));
  const title = "Monthly spending by category";
  const desc =
    `Stacked bars for ${plural(data.months.length, "month", "months")}, ` +
    `${data.months[0] as string} to ${data.months[data.months.length - 1] as string}, ` +
    `${plural(data.series.length, "category", "categories")}. ` +
    `Highest month: ${top.month}, ${fmtCents(top.total)}.`;
  return (
    <Panel title="Trends" wide>
      <ul className="legend" aria-label="Legend">
        {data.series.map((s) => (
          <li key={s.category}>
            <span className="swatch" aria-hidden="true" style={{ background: palette[s.category][theme] }} />
            {s.category}
          </li>
        ))}
      </ul>
      <svg
        className="trends-chart"
        role="img"
        viewBox={`0 0 ${String(W)} ${String(H + LABEL_BAND)}`}
        aria-labelledby={`${id}-t`}
        aria-describedby={`${id}-d`}
      >
        <title id={`${id}-t`}>{title}</title>
        <desc id={`${id}-d`}>{desc}</desc>
        <line className="baseline" x1={0} x2={W} y1={H} y2={H} />
        {bars.map((b) => (
          <g key={b.month}>
            {b.segments
              .filter((s) => s.height > 0)
              .map((s) => (
                <rect
                  key={s.category}
                  x={b.x}
                  y={s.y}
                  width={b.width}
                  height={s.height}
                  fill={palette[s.category][theme]}
                >
                  <title>{`${s.category}, ${b.month}: ${fmtCents(s.cents)}`}</title>
                </rect>
              ))}
            <text className="axis-label" x={b.x + b.width / 2} y={H + 16} textAnchor="middle">
              {shortMonth(b.month)}
            </text>
          </g>
        ))}
      </svg>
      <button
        type="button"
        className="btn"
        aria-expanded={open}
        onClick={() => {
          setOpen((o) => !o);
        }}
      >
        {open ? "Hide data table" : "Show data table"}
      </button>
      {open && (
        <div className="table-scroll">
          <table className="panel-table">
            <caption className="visually-hidden">{title}</caption>
            <thead>
              <tr>
                <th scope="col">Month</th>
                {data.series.map((s) => (
                  <th scope="col" key={s.category}>
                    {s.category}
                  </th>
                ))}
                <th scope="col">Total</th>
              </tr>
            </thead>
            <tbody>
              {raw.map((r, i) => (
                <tr key={r.month}>
                  <th scope="row" className="figure">
                    {r.month}
                  </th>
                  {data.series.map((s) => (
                    <td className="money" key={s.category}>
                      {fmtCents(at(s, i))}
                    </td>
                  ))}
                  <td className="money">{fmtCents(r.total)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  );
}
