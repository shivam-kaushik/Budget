import { render, screen, within } from "@testing-library/react";
import subscriptions from "../api/__fixtures__/subscriptions.json";
import { Subscriptions } from "./Subscriptions";

describe("Subscriptions", () => {
  it("lists each recurring charge", () => {
    render(<Subscriptions rows={subscriptions} />);
    const table = screen.getByRole("table", { name: "Recurring charges" });
    expect(within(table).getAllByRole("columnheader").map((h) => h.textContent)).toEqual([
      "Merchant",
      "Typical",
      "Cadence",
      "Last charge",
    ]);
    const cells = within(within(table).getAllByRole("row")[1] as HTMLElement).getAllByRole("cell");
    expect(["NETFLIX", ...cells.map((c) => c.textContent)]).toEqual([
      "NETFLIX",
      "$15.99",
      "monthly",
      "2026-08-03",
    ]);
    expect(within(table).getByRole("rowheader", { name: "NETFLIX" })).toBeInTheDocument();
  });

  it("has an empty state", () => {
    render(<Subscriptions rows={[]} />);
    expect(screen.getByText("No recurring charges found.")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });
});
