import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { CategoryDelta } from "../api/types";
import { CategoryBreakdown } from "./CategoryBreakdown";

const rows: CategoryDelta[] = [
  { category: "Groceries", current_cents: 24000, baseline_cents: 10000, delta_pct: 140 },
  { category: "Dining", current_cents: 3000, baseline_cents: 0, delta_pct: null },
  { category: "Subscriptions", current_cents: 1599, baseline_cents: 1599, delta_pct: 0 },
  { category: "Health", current_cents: 500, baseline_cents: 900, delta_pct: -44 },
];
const show = (selected: CategoryDelta["category"] | null = null, onSelect = vi.fn()) =>
  render(<CategoryBreakdown rows={rows} caption="Spending by category, August 2026" onSelect={onSelect} theme="light" selected={selected} />);
const row = (name: string) => screen.getByRole("row", { name: new RegExp(name) });

describe("CategoryBreakdown", () => {
  it("is a captioned table with one row per category, amount and change", () => {
    show();
    expect(screen.getByRole("table", { name: "Spending by category, August 2026" })).toBeInTheDocument();
    expect(within(row("Groceries")).getByText("$240.00")).toBeInTheDocument();
    expect(within(row("Groceries")).getByText("+140%")).toBeInTheDocument();
    expect(within(row("Health")).getByText("-44%")).toBeInTheDocument();
    expect(within(row("Dining")).getByText("New")).toBeInTheDocument();
    expect(within(row("Subscriptions")).getByText("0%")).toBeInTheDocument();
  });

  it("shows each category's share of the month", () => {
    show();
    expect(within(row("Groceries")).getByText("82%")).toBeInTheDocument();
    expect(within(row("Dining")).getByText("10%")).toBeInTheDocument();
    expect(within(row("Health")).getByText("2%")).toBeInTheDocument();
  });

  it("shows 0% for a category with no spending this month", () => {
    render(
      <CategoryBreakdown
        rows={[...rows, { category: "Travel", current_cents: 0, baseline_cents: 500, delta_pct: -100 }]}
        caption="c"
        onSelect={vi.fn()}
        theme="light"
        selected={null}
      />,
    );
    expect(within(row("Travel")).getByText("0%")).toBeInTheDocument();
  });

  it("marks the 3-month average only where there is one", () => {
    const { container } = show();
    const ticks = [...container.querySelectorAll<HTMLElement>(".bar-avg")];
    expect(ticks).toHaveLength(3);
    expect(parseFloat(ticks[0]?.style.left ?? "")).toBeCloseTo(41.667, 2);
  });

  it("selects a category from its button and shows the pressed state", async () => {
    const onSelect = vi.fn();
    show("Dining", onSelect);
    expect(screen.getByRole("button", { name: "Show merchants for Dining" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Show merchants for Groceries" })).toHaveAttribute("aria-pressed", "false");
    await userEvent.click(screen.getByRole("button", { name: "Show merchants for Groceries" }));
    expect(onSelect).toHaveBeenCalledWith("Groceries");
  });

  it("copes with no rows", () => {
    render(<CategoryBreakdown rows={[]} caption="c" onSelect={vi.fn()} theme="dark" selected={null} />);
    expect(screen.queryAllByRole("button")).toHaveLength(0);
  });
});
