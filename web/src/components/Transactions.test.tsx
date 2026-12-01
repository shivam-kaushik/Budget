import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import fixture from "../api/__fixtures__/transactions.json";
import type { Transaction } from "../api/types";
import { Transactions } from "./Transactions";

const rows = fixture as Transaction[];
const server = setupServer();
beforeAll(() => {
  server.listen({ onUnhandledFrame: "error" });
});
afterEach(() => {
  server.resetHandlers();
});
afterAll(() => {
  server.close();
});

describe("Transactions", () => {
  it("lists every transaction with its category preselected", () => {
    render(<Transactions rows={rows} month="2026-08" onChanged={() => undefined} />);
    const table = screen.getByRole("table", { name: "Transactions, 2026-08" });
    expect(within(table).getAllByRole("row")).toHaveLength(rows.length + 1);
    expect(screen.getByLabelText("Category of ZZQX THING on 2026-08-05")).toHaveValue("Uncategorized");
    expect(screen.getByLabelText("Category of FARM BOY on 2026-08-15")).toHaveValue("Groceries");
    expect(screen.getByText("-$500.00")).toBeInTheDocument();
  });

  it("offers every category, Uncategorized included", () => {
    render(<Transactions rows={rows} month="2026-08" onChanged={() => undefined} />);
    expect(within(screen.getByLabelText("Category of FARM BOY on 2026-08-15")).getAllByRole("option")).toHaveLength(13);
  });

  it("saves a change and reports it", async () => {
    let body: unknown;
    server.use(
      http.post("*/api/transactions/category", async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ updated: 1 });
      }),
    );
    const onChanged = vi.fn();
    render(<Transactions rows={rows} month="2026-08" onChanged={onChanged} />);
    await userEvent.selectOptions(screen.getByLabelText("Category of ZZQX THING on 2026-08-05"), "Dining");
    await waitFor(() => {
      expect(onChanged).toHaveBeenCalledWith("seed12", "Dining");
    });
    expect(body).toEqual({ id: "seed12", category: "Dining" });
    expect(await screen.findByRole("status")).toHaveTextContent("Saved ZZQX THING as Dining.");
  });

  it("keeps the old category and says so when saving fails", async () => {
    server.use(http.post("*/api/transactions/category", () => new HttpResponse(null, { status: 500 })));
    const onChanged = vi.fn();
    render(<Transactions rows={rows} month="2026-08" onChanged={onChanged} />);
    await userEvent.selectOptions(screen.getByLabelText("Category of ZZQX THING on 2026-08-05"), "Dining");
    expect(await screen.findByText("Couldn't update ZZQX THING.")).toBeInTheDocument();
    expect(onChanged).not.toHaveBeenCalled();
    expect(screen.getByLabelText("Category of ZZQX THING on 2026-08-05")).toHaveValue("Uncategorized");
  });

  it("shows an empty notice", () => {
    render(<Transactions rows={[]} month="2026-08" onChanged={() => undefined} />);
    expect(screen.getByText("No transactions in 2026-08.")).toBeInTheDocument();
  });
});
