import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import merchants from "./api/__fixtures__/merchants.json";
import months from "./api/__fixtures__/months.json";
import overview from "./api/__fixtures__/overview.json";
import review from "./api/__fixtures__/review.json";
import subscriptions from "./api/__fixtures__/subscriptions.json";
import transactions from "./api/__fixtures__/transactions.json";
import trends from "./api/__fixtures__/trends.json";
import App from "./App";
import { prefersDark, prefersReducedMotion } from "./lib/env";

vi.mock("./lib/env", () => ({
  prefersReducedMotion: vi.fn(() => false),
  prefersDark: vi.fn(() => false),
}));

const server = setupServer();
const overviewMonths: string[] = [];
const merchantQueries: string[] = [];
const calls = { review: 0, trends: 0, subscriptions: 0 };
let merchantGate: { category: string; gate: Promise<void> } | null = null;
const TOTALS: Record<string, number> = { "2026-08": 29799, "2026-07": 100, "2026-06": 200 };
let gated: { month: string; gate: Promise<void> } | null = null;
const ok = () => {
  gated = null;
  overviewMonths.length = 0;
  merchantQueries.length = 0;
  merchantGate = null;
  calls.review = 0;
  calls.trends = 0;
  calls.subscriptions = 0;
  server.use(
    http.get("*/api/trends", () => {
      calls.trends += 1;
      return HttpResponse.json(trends);
    }),
    http.get("*/api/review", () => {
      calls.review += 1;
      return HttpResponse.json(review);
    }),
    http.post("*/api/review", () => HttpResponse.json({ updated: 2 })),
    http.get("*/api/merchants", async ({ request }) => {
      const url = new URL(request.url);
      merchantQueries.push(url.search);
      if (merchantGate?.category === url.searchParams.get("category")) await merchantGate.gate;
      return HttpResponse.json(merchants);
    }),
    http.get("*/api/months", () => HttpResponse.json(months)),
    http.get("*/api/transactions", () => HttpResponse.json(transactions)),
    http.get("*/api/subscriptions", () => {
      calls.subscriptions += 1;
      return HttpResponse.json(subscriptions);
    }),
    http.get("*/api/overview", async ({ request }) => {
      const month = new URL(request.url).searchParams.get("month") ?? "";
      overviewMonths.push(month);
      if (gated?.month === month) await gated.gate;
      // 2026-07 has no Dining, to exercise clearing a stale selection.
      const by_category = overview.by_category.filter(
        (r) => month !== "2026-07" || r.category !== "Dining",
      );
      return HttpResponse.json({ ...overview, month, by_category, total_cents: TOTALS[month] ?? 0 });
    }),
  );
};
beforeAll(() => {
  server.listen({ onUnhandledFrame: "error" });
});
beforeEach(() => {
  vi.mocked(prefersDark).mockReturnValue(false);
  vi.mocked(prefersReducedMotion).mockReturnValue(false);
  ok();
});
afterEach(() => {
  server.resetHandlers();
});
afterAll(() => {
  server.close();
});

const openTab = (name: string) =>
  userEvent.click(within(screen.getByRole("navigation", { name: "Sections" })).getByRole("button", { name: new RegExp(`^${name}`) }));

describe("App", () => {
  it('renders the sidebar, a main landmark and the "Budget" heading while loading', () => {
    render(<App />);
    const main = screen.getByRole("main");
    expect(within(main).getByText("Loading…")).toBeInTheDocument();
    expect(within(main).getByRole("heading", { level: 1, name: "Budget" })).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Sections" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Overview" })).not.toBeInTheDocument();
  });

  it("titles the page with the month and links every section", async () => {
    render(<App />);
    expect(await screen.findByRole("heading", { level: 1, name: "August 2026" })).toBeInTheDocument();
    expect(await screen.findByText("$297.99")).toBeInTheDocument();
    const nav = within(screen.getByRole("navigation", { name: "Sections" }));
    expect(nav.getAllByRole("button").map((b) => b.textContent.replace(/\d+$/, ""))).toEqual([
      "Overview", "Trends", "Transactions", "Recurring", "Review", "Import",
    ]); // prettier-ignore
    expect(nav.getByRole("button", { name: "Overview" })).toHaveAttribute("aria-current", "page");
    expect(await nav.findByLabelText(/to review/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Import statements" }));
    expect(screen.getByLabelText("Choose statement files")).toBeInTheDocument();
    expect(nav.getByRole("button", { name: "Import" })).toHaveAttribute("aria-current", "page");
  });

  it("follows the system dark and reduced-motion preferences", async () => {
    vi.mocked(prefersDark).mockReturnValue(true);
    vi.mocked(prefersReducedMotion).mockReturnValue(true);
    const { container } = render(<App />);
    await userEvent.click(await screen.findByText("2026-06"));
    expect(screen.getByRole("slider")).toHaveAttribute("aria-valuetext", "2026-06");
    expect(container.querySelector<HTMLElement>(".shell")?.style.colorScheme).toBe("dark");
  });

  it("selects the newest month and refetches the overview when it changes", async () => {
    render(<App />);
    await screen.findByText("$297.99");
    expect(overviewMonths).toEqual(["2026-08"]);
    await userEvent.click(screen.getByText("2026-07"));
    expect(await screen.findByText("$1.00")).toBeInTheDocument();
    expect(overviewMonths).toEqual(["2026-08", "2026-07"]);
  });

  it("has a month dropdown that switches the overview", async () => {
    render(<App />);
    await screen.findByText("$297.99");
    const select = screen.getByRole("combobox", { name: "Select month" });
    expect(select).toHaveValue("2026-08");
    expect(within(select).getAllByRole("option").map((o) => o.textContent)).toEqual([
      "August 2026",
      "July 2026",
      "June 2026",
      "May 2026",
    ]);
    await userEvent.selectOptions(select, "2026-07");
    expect(await screen.findByText("$1.00")).toBeInTheDocument();
    expect(overviewMonths).toEqual(["2026-08", "2026-07"]);
  });

  it("keeps the newest month's data when an older response lands late", async () => {
    let release = () => {};
    gated = { month: "2026-07", gate: new Promise<void>((r) => (release = r)) };
    render(<App />);
    await screen.findByText("$297.99");
    await userEvent.click(screen.getByText("2026-07"));
    await userEvent.click(screen.getByText("2026-06"));
    expect(await screen.findByText("$2.00")).toBeInTheDocument();
    release();
    await new Promise((r) => setTimeout(r, 20));
    expect(screen.getByText("$2.00")).toBeInTheDocument();
    expect(screen.queryByText("$1.00")).not.toBeInTheDocument();
  });

  it("clears the selection when the new month has no such category", async () => {
    render(<App />);
    await userEvent.click(await screen.findByRole("button", { name: "Show merchants for Dining" }));
    await userEvent.click(screen.getByText("2026-07"));
    await screen.findByText("$1.00");
    expect(screen.queryByRole("button", { pressed: true })).not.toBeInTheDocument();
    await userEvent.click(screen.getByText("2026-08"));
    await screen.findByText("$297.99");
    expect(screen.queryByRole("button", { pressed: true })).not.toBeInTheDocument();
    // A selection the new month also has is kept.
    await userEvent.click(screen.getByRole("button", { name: "Show merchants for Groceries" }));
    await userEvent.click(screen.getByText("2026-06"));
    await screen.findByText("$2.00");
    expect(screen.getByRole("button", { pressed: true })).toHaveAccessibleName(
      "Show merchants for Groceries",
    );
  });

  it("stores the selected category from the table", async () => {
    render(<App />);
    const btn = await screen.findByRole("button", { name: "Show merchants for Dining" });
    await userEvent.click(btn);
    expect(btn).toHaveAttribute("aria-pressed", "true");
  });

  it("renders the overview, insight, trend, subscription and review panels", async () => {
    render(<App />);
    expect(await screen.findByText("Biggest driver: LOBLAWS (1 charges, $200.00).")).toBeInTheDocument();
    expect(screen.getByTestId("vs-average")).toHaveTextContent("up 135% vs average");
    expect(await screen.findByRole("table", { name: "Merchants, all categories, 2026-08" })).toBeInTheDocument();
    // The month analysis: where the money went, how much, and each category's share.
    expect(screen.getByText("Where the money went")).toBeInTheDocument();
    expect(screen.getByText("$297.99 spent in August 2026 across 4 categories.")).toBeInTheDocument();
    expect(screen.getByText("Most went to Groceries: $240.00 (81%).")).toBeInTheDocument();
    // Other sections live on their own tabs.
    expect(screen.queryByRole("img", { name: "Monthly spending by category" })).not.toBeInTheDocument();
    await openTab("Trends");
    expect(screen.getByRole("img", { name: "Monthly spending by category" })).toBeInTheDocument();
    expect(screen.queryByRole("table", { name: "Merchants, all categories, 2026-08" })).not.toBeInTheDocument();
    await openTab("Recurring");
    expect(screen.getByRole("table", { name: "Recurring charges" })).toBeInTheDocument();
    await openTab("Review");
    expect(await screen.findByRole("combobox", { name: "Category for ZZQX THING" })).toBeInTheDocument();
    await openTab("Transactions");
    expect(await screen.findByRole("table", { name: "Transactions, 2026-08" })).toBeInTheDocument();
  });

  it("filters merchants by the selected category and shows all again", async () => {
    render(<App />);
    await screen.findByRole("table", { name: "Merchants, all categories, 2026-08" });
    expect(merchantQueries).toEqual(["?month=2026-08"]);
    await userEvent.click(screen.getByRole("button", { name: "Show merchants for Dining" }));
    expect(await screen.findByRole("table", { name: "Merchants in Dining, 2026-08" })).toBeInTheDocument();
    expect(merchantQueries).toEqual(["?month=2026-08", "?month=2026-08&category=Dining"]);
    await userEvent.click(screen.getByRole("button", { name: "Show all categories" }));
    expect(await screen.findByRole("table", { name: "Merchants, all categories, 2026-08" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { pressed: true })).not.toBeInTheDocument();
  });

  it("refetches review, overview, trends and merchants after a review is applied", async () => {
    render(<App />);
    await screen.findByText("$297.99");
    await openTab("Review");
    const select = await screen.findByRole("combobox", { name: "Category for ZZQX THING" });
    expect([calls.review, calls.trends, overviewMonths.length, merchantQueries.length]).toEqual([1, 1, 1, 1]);
    expect(calls.subscriptions).toBe(1);
    await userEvent.selectOptions(select, "Shopping");
    await userEvent.click(screen.getByRole("button", { name: "Apply category to ZZQX THING" }));
    expect(await screen.findByText("Updated 2 transactions")).toBeInTheDocument();
    await vi.waitFor(() => {
      expect([calls.review, calls.trends, overviewMonths.length, merchantQueries.length]).toEqual([2, 2, 2, 2]);
      expect(calls.subscriptions).toBe(2);
    });
  });

  it("shows a notice in each panel that fails and keeps the rest of the app", async () => {
    const boom = () => new HttpResponse("boom", { status: 500 });
    server.use(
      http.get("*/api/merchants", boom),
      http.get("*/api/trends", boom),
      http.get("*/api/review", boom),
      http.get("*/api/subscriptions", boom),
    );
    render(<App />);
    expect(await screen.findByText("Couldn't load merchants.")).toBeInTheDocument();
    expect(screen.getByText("$297.99")).toBeInTheDocument();
    expect(screen.getByText("Biggest driver: LOBLAWS (1 charges, $200.00).")).toBeInTheDocument();
    expect(screen.queryByText("Couldn't load data.")).not.toBeInTheDocument();
    for (const [tab, text] of [
      ["Trends", "Couldn't load trends."],
      ["Review", "Couldn't load the review queue."],
      ["Recurring", "Couldn't load subscriptions."],
    ] as const) {
      await openTab(tab);
      expect(await screen.findByText(text)).toBeInTheDocument();
    }
  });

  it("clears a panel error when a later fetch succeeds", async () => {
    server.use(
      http.get("*/api/merchants", ({ request }) =>
        new URL(request.url).searchParams.get("category") === "Dining"
          ? new HttpResponse(null, { status: 500 })
          : HttpResponse.json(merchants),
      ),
    );
    render(<App />);
    await userEvent.click(await screen.findByRole("button", { name: "Show merchants for Dining" }));
    expect(await screen.findByText("Couldn't load merchants.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Show merchants for Groceries" }));
    expect(await screen.findByRole("table", { name: "Merchants in Groceries, 2026-08" })).toBeInTheDocument();
    expect(screen.queryByText("Couldn't load merchants.")).not.toBeInTheDocument();
  });

  it("never labels the previous selection's merchant rows with the new one", async () => {
    let release = () => {};
    merchantGate = { category: "Dining", gate: new Promise<void>((r) => (release = r)) };
    render(<App />);
    await screen.findByRole("table", { name: "Merchants, all categories, 2026-08" });
    await userEvent.click(screen.getByRole("button", { name: "Show merchants for Dining" }));
    expect(screen.getByText("Loading merchants…")).toBeInTheDocument();
    expect(screen.queryByRole("table", { name: /^Merchants/ })).not.toBeInTheDocument();
    release();
    expect(await screen.findByRole("table", { name: "Merchants in Dining, 2026-08" })).toBeInTheDocument();
  });

  it("shows the empty state when there are no months", async () => {
    server.use(http.get("*/api/months", () => HttpResponse.json([])));
    render(<App />);
    expect(await screen.findByText("No transactions yet. Import a statement below.")).toBeInTheDocument();
    expect(screen.queryByRole("slider")).not.toBeInTheDocument();
  });

  it("offers the import panel from the empty state and shows the data after an import", async () => {
    let imported = false;
    server.use(
      http.get("*/api/months", () => HttpResponse.json(imported ? months : [])),
      http.post("*/api/import", () => {
        imported = true;
        return HttpResponse.json({
          source: "pdf", parsed: 1, added: 1, duplicates: 0, pending_skipped: 0,
          overlap: false, uncategorized: 0, removed: {},
        }); // prettier-ignore
      }),
    );
    render(<App />);
    await screen.findByText("No transactions yet. Import a statement below.");
    await userEvent.upload(
      screen.getByLabelText("Choose statement files"),
      new File(["%PDF-1.4"], "s.pdf"),
    );
    expect(await screen.findByRole("slider")).toBeInTheDocument();
    expect(screen.getByText("1 added")).toBeInTheDocument();
  });

  it("refetches panels after an import when data already exists", async () => {
    server.use(
      http.post("*/api/import", () =>
        HttpResponse.json({
          source: "pdf", parsed: 1, added: 1, duplicates: 0, pending_skipped: 0,
          overlap: false, uncategorized: 0, removed: {},
        }), // prettier-ignore
      ),
    );
    render(<App />);
    await screen.findByRole("table", { name: "Merchants, all categories, 2026-08" });
    await openTab("Import");
    const before = calls.review;
    await userEvent.upload(
      screen.getByLabelText("Choose statement files"),
      new File(["%PDF-1.4"], "s.pdf"),
    );
    await screen.findByText("1 added");
    await waitFor(() => {
      expect(calls.review).toBe(before + 1);
    });
  });

  it("lists the month's transactions and edits one category", async () => {
    let posted: { id: string; category: string } | undefined;
    server.use(
      http.post("*/api/transactions/category", async ({ request }) => {
        posted = (await request.json()) as { id: string; category: string };
        return HttpResponse.json({ updated: 1 });
      }),
      http.get("*/api/transactions", () =>
        HttpResponse.json(
          transactions.map((t) => (t.id === posted?.id ? { ...t, category: posted.category } : t)),
        ),
      ),
    );
    render(<App />);
    await screen.findByText("$297.99");
    await openTab("Transactions");
    const select = await screen.findByLabelText("Category of ZZQX THING on 2026-08-05");
    expect(select).toHaveValue("Uncategorized");
    const before = calls.review;
    await userEvent.selectOptions(select, "Dining");
    await waitFor(() => {
      expect(posted).toEqual({ id: "seed12", category: "Dining" });
      expect(calls.review).toBe(before + 1); // other panels refetch
    });
    expect(screen.getByLabelText("Category of ZZQX THING on 2026-08-05")).toHaveValue("Dining");
  });

  it("shows a notice when transactions fail to load", async () => {
    server.use(http.get("*/api/transactions", () => new HttpResponse(null, { status: 500 })));
    render(<App />);
    await screen.findByText("$297.99");
    await openTab("Transactions");
    expect(await screen.findByText("Couldn't load transactions.")).toBeInTheDocument();
  });

  it("keeps the selected month after an import", async () => {
    server.use(
      http.post("*/api/import", () =>
        HttpResponse.json({
          source: "pdf", parsed: 1, added: 1, duplicates: 0, pending_skipped: 0,
          overlap: false, uncategorized: 0, removed: {},
        }), // prettier-ignore
      ),
    );
    render(<App />);
    await userEvent.selectOptions(await screen.findByRole("combobox", { name: "Select month" }), "2026-07");
    await screen.findByRole("table", { name: "Merchants, all categories, 2026-07" });
    await openTab("Import");
    await userEvent.upload(
      screen.getByLabelText("Choose statement files"),
      new File(["%PDF-1.4"], "s.pdf"),
    );
    await screen.findByText("1 added");
    expect(screen.getByRole("combobox", { name: "Select month" })).toHaveValue("2026-07");
  });

  it("shows the empty state when the overview is 404", async () => {
    server.use(http.get("*/api/overview", () => new HttpResponse(null, { status: 404 })));
    render(<App />);
    expect(await screen.findByText("No transactions yet. Import a statement below.")).toBeInTheDocument();
  });

  it("shows a plain error without technical details", async () => {
    server.use(http.get("*/api/months", () => new HttpResponse("db exploded", { status: 500 })));
    render(<App />);
    expect(await screen.findByText("Couldn't load data.")).toBeInTheDocument();
    expect(screen.queryByText(/500|exploded|request failed/)).not.toBeInTheDocument();
  });

  it("ignores responses that arrive after unmount", async () => {
    let release = () => {};
    const gate = new Promise<void>((r) => {
      release = r;
    });
    server.use(
      http.get("*/api/months", async () => {
        await gate;
        return HttpResponse.json(months);
      }),
    );
    const { unmount } = render(<App />);
    unmount();
    release();
    await new Promise((r) => setTimeout(r, 20));
    expect(screen.queryByRole("main")).not.toBeInTheDocument();
  });
});
