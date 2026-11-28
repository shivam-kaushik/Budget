import { render, screen } from "@testing-library/react";
import overview from "../api/__fixtures__/overview.json";
import type { Overview as OverviewData } from "../api/types";
import { Overview } from "./Overview";

const data = overview as OverviewData;

describe("Overview", () => {
  it("shows the month total and the vs-average change with an up arrow and words", () => {
    render(<Overview data={data} />);
    expect(screen.getByText("Spent in 2026-08")).toBeInTheDocument();
    expect(screen.getByText("$297.99")).toBeInTheDocument();
    const delta = screen.getByTestId("vs-average");
    expect(delta).toHaveTextContent("▲ up 135% vs average");
    expect(delta).toHaveClass("delta-over");
  });

  it("shows a down arrow below average", () => {
    render(<Overview data={{ ...data, vs_baseline_pct: -8 }} />);
    expect(screen.getByTestId("vs-average")).toHaveTextContent("▼ down 8% vs average");
    expect(screen.getByTestId("vs-average")).toHaveClass("delta-under");
  });

  it("shows no arrow at the average and when there is no average", () => {
    const { rerender } = render(<Overview data={{ ...data, vs_baseline_pct: 0 }} />);
    expect(screen.getByTestId("vs-average")).toHaveTextContent(/^0% vs average$/);
    rerender(<Overview data={{ ...data, vs_baseline_pct: null }} />);
    expect(screen.getByTestId("vs-average")).toHaveTextContent(/^No average yet$/);
  });

  it("has an empty state when nothing was spent", () => {
    render(<Overview data={{ ...data, total_cents: 0, by_category: [] }} />);
    expect(screen.getByText("Nothing spent in 2026-08.")).toBeInTheDocument();
  });
});
