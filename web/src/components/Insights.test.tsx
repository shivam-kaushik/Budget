import { render, screen, within } from "@testing-library/react";
import overview from "../api/__fixtures__/overview.json";
import { Insights } from "./Insights";

describe("Insights", () => {
  it("renders each insight text exactly as the API returns it", () => {
    render(<Insights items={overview.insights} />);
    const list = within(screen.getByRole("region", { name: "Insights" })).getByRole("list");
    expect(within(list).getAllByRole("listitem").map((li) => li.textContent)).toEqual([
      "Groceries is $240.00 this month, 140% above your 3-month average ($100.00).",
      "Biggest driver: LOBLAWS (1 charges, $200.00).",
      "You have 1 recurring charges totalling $15.99/month.",
    ]);
  });

  it("has an empty state", () => {
    render(<Insights items={[]} />);
    expect(screen.getByText("Nothing stands out this month.")).toBeInTheDocument();
    expect(screen.queryByRole("list")).not.toBeInTheDocument();
  });
});
