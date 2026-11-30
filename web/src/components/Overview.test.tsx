import { render, screen } from "@testing-library/react";
import type { Overview as OverviewData } from "../api/types";
import { Overview } from "./Overview";

const data = (over: Partial<OverviewData> = {}): OverviewData => ({
  month: "2026-08",
  total_cents: 29799,
  vs_baseline_pct: 135,
  by_category: [
    { category: "Groceries", current_cents: 24000, baseline_cents: 10000, delta_pct: 140 },
    { category: "Dining", current_cents: 3000, baseline_cents: 833, delta_pct: 260 },
    { category: "Health", current_cents: 1000, baseline_cents: 0, delta_pct: null },
    { category: "Bills", current_cents: 1799, baseline_cents: 0, delta_pct: null },
    { category: "Travel", current_cents: 0, baseline_cents: 500, delta_pct: -100 },
  ],
  insights: [],
  ...over,
});
const show = (o?: Partial<OverviewData>) => render(<Overview data={data(o)} theme="dark" />);

describe("Overview", () => {
  it("shows the month's total and direction in words", () => {
    show();
    expect(screen.getByText("Spent in August 2026")).toBeInTheDocument();
    expect(screen.getByText("$297.99")).toBeInTheDocument();
    expect(screen.getByTestId("vs-average")).toHaveTextContent("up 135% vs average");
  });

  it("says down for a fall, and 'same' or 'no average' without a direction", () => {
    const { rerender } = show({ vs_baseline_pct: -20 });
    expect(screen.getByTestId("vs-average")).toHaveTextContent("down 20% vs average");
    rerender(<Overview data={data({ vs_baseline_pct: 0 })} theme="dark" />);
    expect(screen.getByTestId("vs-average")).toHaveTextContent("Same as your average");
    rerender(<Overview data={data({ vs_baseline_pct: null })} theme="dark" />);
    expect(screen.getByTestId("vs-average")).toHaveTextContent("No average yet");
  });

  it("describes category shares in text and lists the top three", () => {
    show();
    const bar = screen.getByRole("img", { name: /^Share of spending: / });
    expect(bar).toHaveAccessibleName("Share of spending: Groceries 81%, Dining 10%, Health 3%, Bills 6%");
    expect(screen.getAllByRole("listitem").map((li) => li.textContent)).toEqual([
      "Groceries 81%",
      "Dining 10%",
      "Health 3%",
    ]);
  });

  it("has no share bar when every category is zero", () => {
    show({ by_category: [{ category: "Travel", current_cents: 0, baseline_cents: 500, delta_pct: -100 }] });
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
  });

  it("says so when nothing was spent", () => {
    show({ by_category: [] });
    expect(screen.getByText("Nothing spent in August 2026.")).toBeInTheDocument();
  });
});
