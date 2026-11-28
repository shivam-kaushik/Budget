import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { CategoryDelta } from "../api/types";
import { DataTable } from "./DataTable";

const rows: CategoryDelta[] = [
  { category: "Groceries", current_cents: 24000, baseline_cents: 10000, delta_pct: 12 },
  { category: "Dining", current_cents: 123456, baseline_cents: 833, delta_pct: -8 },
  { category: "Subscriptions", current_cents: 1599, baseline_cents: 1599, delta_pct: 0 },
  { category: "Travel", current_cents: 0, baseline_cents: 0, delta_pct: null },
];

const setup = (visuallyHidden = false) => {
  const onSelect = vi.fn();
  const onHover = vi.fn();
  render(
    <DataTable
      rows={rows}
      caption="Spending by category, 2026-08"
      onSelect={onSelect}
      onFocusRow={onHover}
      theme="light"
      visuallyHidden={visuallyHidden}
    />,
  );
  return { onSelect, onHover, table: screen.getByRole("table", { name: "Spending by category, 2026-08" }) };
};

describe("DataTable", () => {
  it("renders a captioned table with one row per category", () => {
    const { table } = setup();
    expect(within(table).getAllByRole("columnheader").map((h) => h.textContent)).toEqual([
      "Category",
      "Amount",
      "vs average",
    ]);
    expect(within(table).getAllByRole("row")).toHaveLength(rows.length + 1);
  });

  it("formats amounts with fmtCents and deltas with a sign", () => {
    const { table } = setup();
    for (const text of ["$240.00", "$1,234.56", "$15.99", "$0.00", "+12%", "-8%", "0%", "—"])
      expect(within(table).getByText(text)).toBeInTheDocument();
  });

  it("selects a category from its row button", async () => {
    const { onSelect } = setup();
    await userEvent.click(screen.getByRole("button", { name: "Show merchants for Dining" }));
    expect(onSelect).toHaveBeenCalledWith("Dining");
  });

  it("mirrors keyboard focus to the city as a hover", async () => {
    const { onHover } = setup(true);
    await userEvent.tab();
    expect(onHover).toHaveBeenLastCalledWith("Groceries");
    await userEvent.tab();
    expect(onHover).toHaveBeenLastCalledWith("Dining");
    await userEvent.click(document.body);
    expect(onHover).toHaveBeenLastCalledWith(null);
  });

  it("stays in the accessibility tree when visually hidden", () => {
    const { table } = setup(true);
    expect(table).toHaveClass("visually-hidden");
    expect(table).toBeVisible();
    expect(screen.getAllByRole("button")).toHaveLength(rows.length);
  });

  it("is visible as the hero without the 3D scene", () => {
    const { table } = setup(false);
    expect(table).not.toHaveClass("visually-hidden");
  });
});
