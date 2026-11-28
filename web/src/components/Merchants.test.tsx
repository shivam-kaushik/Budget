import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import merchants from "../api/__fixtures__/merchants.json";
import { Merchants } from "./Merchants";

describe("Merchants", () => {
  it("lists all merchants for the month when no category is selected", () => {
    render(<Merchants rows={merchants} month="2026-08" category={null} onShowAll={vi.fn()} />);
    const table = screen.getByRole("table", { name: "Merchants, all categories, 2026-08" });
    expect(within(table).getAllByRole("rowheader").map((c) => c.textContent)).toEqual([
      "LOBLAWS",
      "FARM BOY",
      "PIZZA PLACE",
      "NETFLIX",
      "ZZQX THING",
    ]);
    const first = within(table).getAllByRole("row")[1] as HTMLElement;
    expect(within(first).getAllByRole("cell").map((c) => c.textContent)).toEqual(["1", "$200.00"]);
    expect(screen.queryByRole("button", { name: "Show all categories" })).not.toBeInTheDocument();
  });

  it("names the selected category and clears it from the keyboard", async () => {
    const onShowAll = vi.fn();
    render(
      <Merchants rows={merchants.slice(0, 2)} month="2026-08" category="Groceries" onShowAll={onShowAll} />,
    );
    expect(screen.getByRole("table", { name: "Merchants in Groceries, 2026-08" })).toBeInTheDocument();
    await userEvent.tab();
    expect(screen.getByRole("button", { name: "Show all categories" })).toHaveFocus();
    await userEvent.keyboard("{Enter}");
    expect(onShowAll).toHaveBeenCalledTimes(1);
  });

  it("has empty states for a category and for the month", () => {
    const { rerender } = render(
      <Merchants rows={[]} month="2026-08" category="Travel" onShowAll={vi.fn()} />,
    );
    expect(screen.getByText("No Travel merchants in 2026-08.")).toBeInTheDocument();
    rerender(<Merchants rows={[]} month="2026-08" category={null} onShowAll={vi.fn()} />);
    expect(screen.getByText("No merchants in 2026-08.")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });
});
