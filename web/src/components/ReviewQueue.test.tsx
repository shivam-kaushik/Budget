import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { ReviewQueue } from "./ReviewQueue";

const server = setupServer();
const posted: unknown[] = [];
beforeAll(() => {
  server.listen({ onUnhandledFrame: "error" });
});
beforeEach(() => {
  posted.length = 0;
  server.use(
    http.post("*/api/review", async ({ request }) => {
      posted.push(await request.json());
      return HttpResponse.json({ updated: 2 });
    }),
  );
});
afterEach(() => {
  server.resetHandlers();
});
afterAll(() => {
  server.close();
});

const items = [
  { merchant: "ZZQX THING", count: 2 },
  { merchant: "QQ SHOP", count: 1 },
];

describe("ReviewQueue", () => {
  it("lists each merchant with a labelled category select that excludes Uncategorized", () => {
    render(<ReviewQueue items={items} onApplied={vi.fn()} />);
    expect(screen.getByText("ZZQX THING")).toBeInTheDocument();
    expect(screen.getByText("2 transactions")).toBeInTheDocument();
    expect(screen.getByText("1 transaction")).toBeInTheDocument();
    const select = screen.getByRole("combobox", { name: "Category for ZZQX THING" });
    const options = within(select).getAllByRole("option").map((o) => o.textContent);
    expect(options[0]).toBe("Choose a category");
    expect(options).toContain("Groceries");
    expect(options).toContain("Card payment");
    expect(options).not.toContain("Uncategorized");
  });

  it("asks for a category before applying", async () => {
    render(<ReviewQueue items={items} onApplied={vi.fn()} />);
    await userEvent.click(screen.getByRole("button", { name: "Apply category to ZZQX THING" }));
    expect(screen.getByRole("status")).toHaveTextContent("Choose a category for ZZQX THING first.");
    expect(posted).toEqual([]);
  });

  it("applies from the keyboard, shows the count and asks the app to refetch", async () => {
    const onApplied = vi.fn();
    render(<ReviewQueue items={items} onApplied={onApplied} />);
    await userEvent.tab();
    const select = screen.getByRole("combobox", { name: "Category for ZZQX THING" });
    expect(select).toHaveFocus();
    await userEvent.selectOptions(select, "Shopping");
    await userEvent.tab();
    expect(screen.getByRole("button", { name: "Apply category to ZZQX THING" })).toHaveFocus();
    await userEvent.keyboard("{Enter}");
    expect(await screen.findByText("Updated 2 transactions")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Updated 2 transactions");
    // The applied row is about to leave the queue, so focus moves to the result, not the body.
    expect(screen.getByRole("status")).toHaveFocus();
    expect(posted).toEqual([{ merchant: "ZZQX THING", category: "Shopping" }]);
    expect(onApplied).toHaveBeenCalledTimes(1);
    // Stays disabled until the refetched queue replaces the row: no double apply.
    expect(screen.getByRole("button", { name: "Apply category to ZZQX THING" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Apply category to QQ SHOP" })).toBeEnabled();
  });

  it("says transaction in the singular for one", async () => {
    server.use(http.post("*/api/review", () => HttpResponse.json({ updated: 1 })));
    render(<ReviewQueue items={items} onApplied={vi.fn()} />);
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Category for QQ SHOP" }), "Bills");
    await userEvent.click(screen.getByRole("button", { name: "Apply category to QQ SHOP" }));
    expect(await screen.findByRole("status")).toHaveTextContent(/^Updated 1 transaction$/);
  });

  it("keeps the item and says so when the update fails", async () => {
    server.use(http.post("*/api/review", () => new HttpResponse("boom", { status: 500 })));
    const onApplied = vi.fn();
    render(<ReviewQueue items={items} onApplied={onApplied} />);
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Category for QQ SHOP" }), "Bills");
    await userEvent.click(screen.getByRole("button", { name: "Apply category to QQ SHOP" }));
    expect(await screen.findByText("Couldn't update QQ SHOP.")).toBeInTheDocument();
    expect(screen.queryByText(/500|boom/)).not.toBeInTheDocument();
    expect(screen.getByText("QQ SHOP")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Apply category to QQ SHOP" })).toBeEnabled();
    expect(onApplied).not.toHaveBeenCalled();
  });

  it("has an empty state", () => {
    render(<ReviewQueue items={[]} onApplied={vi.fn()} />);
    expect(screen.getByText("Nothing to review. Every merchant has a category.")).toBeInTheDocument();
  });
});
