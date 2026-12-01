import { scaleBand, scaleLinear } from "d3-scale";
import { useId, useState } from "react";
import type { Category, Trends as TrendsData } from "../api/types";
import type { ThemeName } from "../design/tokens";
import { fmtCents } from "../lib/money";
import { palette } from "../design/palette";
import { monthLabel } from "../lib/format";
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

const W = 480;
const H = 220;
const LABEL_BAND = 24;
const TOP_BAND = 16; // room above the tallest bar for its total
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
// "2026-07" -> "Jul 26"; the scrubber and the table keep the full month.
const shortMonth = (m: string) => `${MON[Number(m.slice(5, 7)) - 1] as string} ${m.slice(2, 4)}`;
/** "$298", "$1.2k": short enough to sit above a bar. */
const compact = (cents: number) =>
  cents >= 100_000 ? `$${(cents / 100_000).toFixed(1)}k` : `$${String(Math.round(cents / 100))}`;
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

export const RANGES = [
  { id: "1m", label: "Last month" },
  { id: "6m", label: "6 months" },
  { id: "12m", label: "12 months" },
  { id: "ytd", label: "Year to date" },
  { id: "all", label: "All time" },
] as const;
export type Range = (typeof RANGES)[number]["id"];
const BACK: Record<"1m" | "6m" | "12m", number> = { "1m": 1, "6m": 6, "12m": 12 };

/** Index of the first month in range. `months` is ascending; ranges end at the newest month. */
export function rangeStart(months: string[], range: Range): number {
  if (range === "all") return 0;
  if (range === "ytd") {
    const year = (months[months.length - 1] as string).slice(0, 4);
    return months.findIndex((m) => m.startsWith(year));
  }
  return Math.max(0, months.length - BACK[range]);
}

/** Drawn height of a bar: its segments all sit under `total`. */
const heightOf = (b: Bar) => b.segments.reduce((a, s) => a + s.height, 0);

const plural = (n: number, one: string, many: string) => `${String(n)} ${n === 1 ? one : many}`;

export function Trends({ data: all, theme }: { data: TrendsData; theme: ThemeName }) {
  const [open, setOpen] = useState(false);
  const [hover, setHover] = useState<string | null>(null);
  const [range, setRange] = useState<Range>("all");
  // Empty means every category; otherwise only the picked ones.
  const [picked, setPicked] = useState<Category[]>([]);
  const id = useId();
  if (all.months.length === 0)
    return (
      <Panel title="Trends" wide>
        <p className="notice">No monthly history yet.</p>
      </Panel>
    );
  const start = rangeStart(all.months, range);
  const data: TrendsData = {
    months: all.months.slice(start),
    series: all.series
      .filter((s) => picked.length === 0 || picked.includes(s.category))
      .map((s) => ({ category: s.category, values_cents: s.values_cents.slice(start) })),
  };
  const toggle = (c: Category) => {
    setPicked(picked.length === 0 ? [c] : picked.includes(c) ? picked.filter((p) => p !== c) : [...picked, c]);
  };
  const bars = stackBars(data, W, H);
  const raw = data.months.map((month, i) => ({
    month,
    total: data.series.reduce((a, s) => a + at(s, i), 0),
  }));
  const top = raw.reduce((a, b) => (b.total > a.total ? b : a));
  const sum = raw.reduce((a, r) => a + r.total, 0);
  const every = Math.ceil(data.months.length / 12);
  const hovered = hover === null ? -1 : data.months.indexOf(hover);
  const tip =
    hovered < 0
      ? null
      : {
          month: data.months[hovered] as string,
          total: (raw[hovered] as { total: number }).total,
          left: ((bars[hovered] as Bar).x + (bars[hovered] as Bar).width / 2) / W,
          rows: data.series
            .map((s) => ({ category: s.category, cents: at(s, hovered) }))
            .filter((r) => r.cents !== 0)
            .sort((a, b) => b.cents - a.cents),
        };
  const title = "Monthly spending by category";
  const desc =
    `Stacked bars for ${plural(data.months.length, "month", "months")}, ` +
    `${data.months[0] as string} to ${data.months[data.months.length - 1] as string}, ` +
    `${plural(data.series.length, "category", "categories")}. ` +
    `Highest month: ${top.month}, ${fmtCents(top.total)}.`;
  return (
    <Panel title="Trends" wide>
      <div className="filters">
        <div className="chips" role="radiogroup" aria-label="Time range">
          {RANGES.map((r) => (
            <label key={r.id} className="chip">
              <input
                type="radio"
                name={`${id}-range`}
                checked={range === r.id}
                onChange={() => {
                  setRange(r.id);
                }}
              />
              <span>{r.label}</span>
            </label>
          ))}
        </div>
        <div className="chips" role="group" aria-label="Categories">
          <button type="button" className="btn" disabled={picked.length === 0} onClick={() => { setPicked([]); }}>
            All categories
          </button>
          {all.series.map((s) => (
            <label key={s.category} className="chip">
              <input
                type="checkbox"
                checked={picked.length === 0 || picked.includes(s.category)}
                onChange={() => {
                  toggle(s.category);
                }}
              />
              <span>{s.category}</span>
            </label>
          ))}
        </div>
      </div>
      <p className="panel-sub">
        {`${fmtCents(sum)} total · ${fmtCents(Math.round(sum / data.months.length))}/month`}
      </p>
      <ul className="legend" aria-label="Legend">
        {data.series.map((s) => (
          <li key={s.category}>
            <span className="swatch" aria-hidden="true" style={{ background: palette[s.category][theme] }} />
            {s.category}
          </li>
        ))}
      </ul>
      <div className="chart-wrap">
      <svg
        className="trends-chart"
        role="img"
        viewBox={`0 0 ${String(W)} ${String(TOP_BAND + H + LABEL_BAND)}`}
        aria-labelledby={`${id}-t`}
        aria-describedby={`${id}-d`}
      >
        <title id={`${id}-t`}>{title}</title>
        <desc id={`${id}-d`}>{desc}</desc>
        <g transform={`translate(0 ${String(TOP_BAND)})`}>
        <line className="baseline" x1={0} x2={W} y1={H} y2={H} />
        {bars.map((b, i) => (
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
            {every === 1 && b.total > 0 && (
              <text className="bar-total" x={b.x + b.width / 2} y={H - heightOf(b) - 4} textAnchor="middle">
                {compact(b.total)}
              </text>
            )}
            <rect
              className="hit"
              data-month={b.month}
              x={b.x - 4}
              y={0}
              width={b.width + 8}
              height={H}
              fill="transparent"
              onMouseEnter={() => {
                setHover(b.month);
              }}
              onMouseLeave={() => {
                setHover(null);
              }}
            />
            {i % every === 0 && (
              <text className="axis-label" x={b.x + b.width / 2} y={H + 16} textAnchor="middle">
                {shortMonth(b.month)}
              </text>
            )}
          </g>
        ))}
        </g>
      </svg>
      {tip && (
        <div
          className="chart-tip"
          role="tooltip"
          style={{ left: `${String(Math.min(82, Math.max(18, tip.left * 100)))}%` }}
        >
          <p className="chart-tip-month">{monthLabel(tip.month)}</p>
          <p className="chart-tip-row chart-tip-total">
            <span>Total</span>
            <span>{fmtCents(tip.total)}</span>
          </p>
          {tip.rows.map((r) => (
            <p key={r.category} className="chart-tip-row">
              <span>
                <span className="swatch" aria-hidden="true" style={{ background: palette[r.category][theme] }} />
                {r.category}
              </span>
              <span>{fmtCents(r.cents)}</span>
            </p>
          ))}
        </div>
      )}
      </div>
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
