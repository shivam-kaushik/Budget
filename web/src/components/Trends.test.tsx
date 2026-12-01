import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import fc from "fast-check";
import trends from "../api/__fixtures__/trends.json";
import { CATEGORIES } from "../design/tokens";
import type { Trends as TrendsData } from "../api/types";
import { rangeStart, stackBars, Trends } from "./Trends";

const data = trends as TrendsData;

describe("stackBars", () => {
  it("makes one segment per category-month, heights proportional to cents", () => {
    const arb = fc
      .record({
        n: fc.integer({ min: 1, max: 12 }),
        cats: fc.uniqueArray(fc.constantFrom(...CATEGORIES), { minLength: 1, maxLength: 13 }),
        height: fc.integer({ min: 10, max: 1000 }),
      })
      .chain(({ n, cats, height }) =>
        fc.record({
          height: fc.constant(height),
          months: fc.constant(Array.from({ length: n }, (_, i) => `2026-${String(i + 1).padStart(2, "0")}`)),
          series: fc.tuple(
            ...cats.map((category) =>
              fc.record({
                category: fc.constant(category),
                values_cents: fc.array(fc.integer({ min: -5000, max: 1_000_000 }), {
                  minLength: n,
                  maxLength: n,
                }),
              }),
            ),
          ),
        }),
      );
    fc.assert(
      fc.property(arb, ({ height, months, series }) => {
        const bars = stackBars({ months, series }, 600, height);
        expect(bars).toHaveLength(months.length);
        const totals = bars.map((b) => b.total);
        const max = Math.max(...totals);
        for (const bar of bars) {
          expect(bar.segments).toHaveLength(series.length);
          const sum = bar.segments.reduce((a, s) => a + s.height, 0);
          // stacked segments add up to the month total's height
          expect(sum).toBeCloseTo(max > 0 ? (bar.total / max) * height : 0, 6);
          let top = height;
          for (const s of bar.segments) {
            const cents = Math.max(0, s.cents);
            expect(s.height).toBeCloseTo(max > 0 ? (cents / max) * height : 0, 6);
            expect(s.y).toBeCloseTo(top - s.height, 6);
            top = s.y;
          }
          expect(bar.x).toBeGreaterThanOrEqual(0);
          expect(bar.x + bar.width).toBeLessThanOrEqual(600 + 1e-6);
        }
      }),
    );
  });
});

describe("Trends", () => {
  it("draws an accessible stacked bar chart with a legend", () => {
    render(<Trends data={data} theme="light" />);
    const chart = screen.getByRole("img", { name: "Monthly spending by category" });
    expect(chart).toHaveAccessibleDescription(
      "Stacked bars for 4 months, 2026-05 to 2026-08, 4 categories. Highest month: 2026-08, $297.99.",
    );
    // zero-cent segments are not drawn
    expect(chart.querySelectorAll("rect:not(.hit)")).toHaveLength(12);
    expect(chart.querySelector("rect title")?.textContent).toBe("Groceries, 2026-05: $100.00");
    const legend = screen.getByRole("list", { name: "Legend" });
    expect(within(legend).getAllByRole("listitem").map((li) => li.textContent)).toEqual([
      "Dining",
      "Groceries",
      "Subscriptions",
      "Uncategorized",
    ]);
  });

  it("toggles a data table with the same numbers from the keyboard", async () => {
    render(<Trends data={data} theme="dark" />);
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
    const toggle = screen.getByRole("button", { name: "Show data table" });
    await userEvent.click(toggle);
    await userEvent.click(toggle);
    expect(toggle).toHaveFocus();
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    await userEvent.keyboard("{Enter}");
    const table = screen.getByRole("table", { name: "Monthly spending by category" });
    expect(within(table).getAllByRole("columnheader").map((h) => h.textContent)).toEqual([
      "Month",
      "Dining",
      "Groceries",
      "Subscriptions",
      "Uncategorized",
      "Total",
    ]);
    const last = within(table).getAllByRole("row")[4] as HTMLElement;
    expect(within(last).getByRole("rowheader")).toHaveTextContent("2026-08");
    expect(within(last).getAllByRole("cell").map((c) => c.textContent)).toEqual([
      "$30.00",
      "$240.00",
      "$15.99",
      "$12.00",
      "$297.99",
    ]);
    expect(screen.getByRole("button", { name: "Hide data table" })).toHaveAttribute("aria-expanded", "true");
    await userEvent.keyboard(" ");
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("clamps net refunds to zero in the bars but shows them in the table", async () => {
    render(
      <Trends data={{ months: ["2026-08"], series: [{ category: "Travel", values_cents: [-500] }] }} theme="light" />,
    );
    expect(screen.getByRole("img").querySelectorAll("rect:not(.hit)")).toHaveLength(0);
    await userEvent.click(screen.getByRole("button", { name: "Show data table" }));
    expect(screen.getAllByText("-$5.00")).toHaveLength(2);
  });

  it("treats a missing value in a short series as zero", async () => {
    render(
      <Trends
        data={{ months: ["2026-07", "2026-08"], series: [{ category: "Travel", values_cents: [700] }] }}
        theme="light"
      />,
    );
    expect(screen.getByRole("img").querySelectorAll("rect:not(.hit)")).toHaveLength(1);
    await userEvent.click(screen.getByRole("button", { name: "Show data table" }));
    expect(screen.getAllByText("$0.00")).toHaveLength(2);
  });

  it("has an empty state", () => {
    render(<Trends data={{ months: [], series: [] }} theme="light" />);
    expect(screen.getByText("No monthly history yet.")).toBeInTheDocument();
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
  });
});

describe("rangeStart", () => {
  const ms = ["2025-11", "2025-12", "2026-01", "2026-02", "2026-03"];
  it.each([
    ["1m", 4],
    ["6m", 0],
    ["12m", 0],
    ["ytd", 2],
    ["all", 0],
  ] as const)("%s starts at index %i", (range, i) => {
    expect(rangeStart(ms, range)).toBe(i);
  });
  it("counts back from the newest month", () => {
    const long = Array.from({ length: 14 }, (_, i) => `2025-${String(i + 1).padStart(2, "0")}`.replace("2025-13", "2026-01").replace("2025-14", "2026-02"));
    expect(rangeStart(long, "6m")).toBe(8);
    expect(rangeStart(long, "12m")).toBe(2);
  });
});

describe("Trends filters", () => {
  const cat = (name: string) => screen.getByRole("checkbox", { name });
  it("defaults to all time and every category", () => {
    render(<Trends data={data} theme="light" />);
    expect(screen.getByRole("radio", { name: "All time" })).toBeChecked();
    for (const c of ["Dining", "Groceries", "Subscriptions", "Uncategorized"]) expect(cat(c)).toBeChecked();
  });

  it("narrows to the last month and shows its total", async () => {
    render(<Trends data={data} theme="light" />);
    await userEvent.click(screen.getByRole("radio", { name: "Last month" }));
    expect(screen.getByRole("img")).toHaveAccessibleDescription(
      "Stacked bars for 1 month, 2026-08 to 2026-08, 4 categories. Highest month: 2026-08, $297.99.",
    );
    expect(screen.getByText("$297.99 total · $297.99/month")).toBeInTheDocument();
  });

  it("shows year to date across a year boundary", async () => {
    const multi: TrendsData = {
      months: ["2025-12", "2026-01", "2026-02"],
      series: [{ category: "Dining", values_cents: [100, 200, 400] }],
    };
    render(<Trends data={multi} theme="light" />);
    await userEvent.click(screen.getByRole("radio", { name: "Year to date" }));
    expect(screen.getByText("$6.00 total · $3.00/month")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("radio", { name: "12 months" }));
    expect(screen.getByText("$7.00 total · $2.33/month")).toBeInTheDocument();
  });

  it("picks one, several, then all categories", async () => {
    render(<Trends data={data} theme="light" />);
    const legend = () =>
      within(screen.getByRole("list", { name: "Legend" })).getAllByRole("listitem").map((li) => li.textContent);
    const all = screen.getByRole("button", { name: "All categories" });
    expect(all).toBeDisabled();
    await userEvent.click(cat("Dining"));
    expect(legend()).toEqual(["Dining"]);
    expect(cat("Groceries")).not.toBeChecked();
    expect(screen.getByRole("img")).toHaveAccessibleDescription(/1 category\./);
    await userEvent.click(cat("Groceries"));
    expect(legend()).toEqual(["Dining", "Groceries"]);
    await userEvent.click(cat("Dining"));
    await userEvent.click(cat("Groceries"));
    expect(legend()).toHaveLength(4);
    await userEvent.click(cat("Dining"));
    expect(all).toBeEnabled();
    await userEvent.click(all);
    expect(legend()).toHaveLength(4);
  });

  it("thins month labels when there are many months", () => {
    const months = Array.from({ length: 24 }, (_, i) => `${i < 12 ? "2024" : "2025"}-${String((i % 12) + 1).padStart(2, "0")}`);
    render(<Trends data={{ months, series: [{ category: "Dining", values_cents: months.map(() => 100) }] }} theme="light" />);
    expect(screen.getByRole("img").querySelectorAll("text")).toHaveLength(12);
  });
});

describe("Trends hover", () => {
  const column = (container: HTMLElement, month: string) =>
    container.querySelector<SVGRectElement>(`rect[data-month="${month}"]`) as SVGRectElement;

  it("shows the month's total and each category's amount while hovering", async () => {
    const { container } = render(<Trends data={data} theme="light" />);
    expect(screen.queryByRole("tooltip")).not.toBeInTheDocument();
    await userEvent.hover(column(container, "2026-08"));
    const tip = within(screen.getByRole("tooltip"));
    expect(tip.getByText("August 2026")).toBeInTheDocument();
    expect(tip.getByText("Total")).toBeInTheDocument();
    expect(tip.getByText("$297.99")).toBeInTheDocument();
    expect(tip.getByText("Groceries")).toBeInTheDocument();
    expect(tip.getByText("$240.00")).toBeInTheDocument();
    await userEvent.unhover(column(container, "2026-08"));
    expect(screen.queryByRole("tooltip")).not.toBeInTheDocument();
  });

  it("leaves out categories with nothing in that month", async () => {
    const { container } = render(<Trends data={data} theme="light" />);
    await userEvent.hover(column(container, "2026-05"));
    expect(within(screen.getByRole("tooltip")).queryByText("Dining")).not.toBeInTheDocument();
  });

  it("tracks the hovered range and picked categories", async () => {
    const { container } = render(<Trends data={data} theme="light" />);
    await userEvent.click(screen.getByLabelText("Groceries"));
    await userEvent.hover(column(container, "2026-08"));
    const tip = within(screen.getByRole("tooltip"));
    expect(tip.getAllByText("$240.00")).toHaveLength(2); // the category and the total
  });

  it("labels each bar with a compact total when there are few months", () => {
    render(<Trends data={data} theme="light" />);
    const labels = [...screen.getByRole("img").querySelectorAll("text.bar-total")].map((t) => t.textContent);
    expect(labels).toEqual(["$116", "$141", "$124", "$298"]); // May..Aug
  });

  it("uses k for thousands and skips bar labels for long ranges", () => {
    const big = { months: ["2026-01"], series: [{ category: "Travel" as const, values_cents: [123456] }] };
    const { unmount } = render(<Trends data={big} theme="light" />);
    expect(screen.getByRole("img").querySelector("text.bar-total")?.textContent).toBe("$1.2k");
    unmount();
    const months = ["2025-12", ...Array.from({ length: 12 }, (_, i) => `2026-${String(i + 1).padStart(2, "0")}`)];
    render(<Trends data={{ months, series: [{ category: "Dining", values_cents: months.map(() => 100) }] }} theme="light" />);
    expect(screen.getByRole("img").querySelectorAll("text.bar-total")).toHaveLength(0);
  });
});
