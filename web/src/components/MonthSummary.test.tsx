import { render, screen } from "@testing-library/react";
import type { CategoryDelta } from "../api/types";
import { MonthSummary, sharePct, totalOf } from "./MonthSummary";

const row = (category: CategoryDelta["category"], current_cents: number): CategoryDelta => ({
  category,
  current_cents,
  baseline_cents: 0,
  delta_pct: null,
});
const rows = [row("Groceries", 24000), row("Dining", 3000), row("Health", 0), row("Transit", -500)];

describe("totals", () => {
  it("sums only positive spending", () => {
    expect(totalOf(rows)).toBe(27000);
  });
  it("rounds each share and is 0 for an empty month", () => {
    expect(sharePct(3000, 27000)).toBe(11);
    expect(sharePct(5, 0)).toBe(0);
  });
});

describe("MonthSummary", () => {
  it("says where the money went", () => {
    render(<MonthSummary rows={rows} month="2026-08" />);
    expect(screen.getByText("$270.00 spent in August 2026 across 2 categories.")).toBeInTheDocument();
    expect(screen.getByText("Most went to Groceries: $240.00 (89%).")).toBeInTheDocument();
  });
  it("uses the singular for one category", () => {
    render(<MonthSummary rows={[row("Dining", 100)]} month="2026-08" />);
    expect(screen.getByText("$1.00 spent in August 2026 across 1 category.")).toBeInTheDocument();
  });
  it("handles a month with no spending", () => {
    render(<MonthSummary rows={[row("Health", 0)]} month="2026-08" />);
    expect(screen.getByText("No spending in August 2026.")).toBeInTheDocument();
  });
});
