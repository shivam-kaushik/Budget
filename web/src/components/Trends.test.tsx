import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import fc from "fast-check";
import trends from "../api/__fixtures__/trends.json";
import { CATEGORIES } from "../design/tokens";
import type { Trends as TrendsData } from "../api/types";
import { stackBars, Trends } from "./Trends";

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
    expect(chart.querySelectorAll("rect")).toHaveLength(12);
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
    await userEvent.tab();
    const toggle = screen.getByRole("button", { name: "Show data table" });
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
    expect(screen.getByRole("img").querySelectorAll("rect")).toHaveLength(0);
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
    expect(screen.getByRole("img").querySelectorAll("rect")).toHaveLength(1);
    await userEvent.click(screen.getByRole("button", { name: "Show data table" }));
    expect(screen.getAllByText("$0.00")).toHaveLength(2);
  });

  it("has an empty state", () => {
    render(<Trends data={{ months: [], series: [] }} theme="light" />);
    expect(screen.getByText("No monthly history yet.")).toBeInTheDocument();
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
  });
});
