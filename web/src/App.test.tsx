import { act, render, screen, within } from "@testing-library/react";
import type { ComponentProps, ReactElement } from "react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import merchants from "./api/__fixtures__/merchants.json";
import months from "./api/__fixtures__/months.json";
import overview from "./api/__fixtures__/overview.json";
import review from "./api/__fixtures__/review.json";
import subscriptions from "./api/__fixtures__/subscriptions.json";
import trends from "./api/__fixtures__/trends.json";
import App from "./App";
import type { SpendingCity } from "./scene/SpendingCity";
import { hasWebGL, prefersDark, prefersReducedMotion } from "./lib/env";

vi.mock("./lib/env", () => ({
  hasWebGL: vi.fn(() => false),
  prefersReducedMotion: vi.fn(() => false),
  prefersDark: vi.fn(() => false),
}));
// jsdom has no WebGL: stand the Canvas in with a div; SpendingCity is tested with the test renderer.
// The stand-in never renders its children, but records the SpendingCity props it was given.
let city: ComponentProps<typeof SpendingCity> | undefined;
vi.mock("@react-three/fiber", async (orig) => ({
  ...(await orig<typeof import("@react-three/fiber")>()),
  Canvas: ({ children }: { children: ReactElement<ComponentProps<typeof SpendingCity>> }) => {
    city = children.props;
    return <div data-testid="canvas" />;
  },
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
  vi.mocked(hasWebGL).mockReturnValue(false);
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

describe("App", () => {
  it('renders main landmark with heading "Budget"', async () => {
    render(<App />);
    const main = screen.getByRole("main");
    expect(within(main).getByText("Loading…")).toBeInTheDocument();
    expect(within(main).getByRole("heading", { level: 1, name: "Budget" })).toBeInTheDocument();
    expect(await screen.findByText("$297.99")).toBeInTheDocument();
  });

  it("renders 2D fallback when WebGL unavailable", async () => {
    render(<App />);
    const table = await screen.findByRole("table", { name: "Spending by category, 2026-08" });
    expect(table).not.toHaveClass("visually-hidden");
    expect(screen.queryByTestId("canvas")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Reset view" })).not.toBeInTheDocument();
  });

  it("with WebGL, shows the canvas, the scrubber and a hidden-but-accessible table", async () => {
    vi.mocked(hasWebGL).mockReturnValue(true);
    vi.mocked(prefersDark).mockReturnValue(true);
    render(<App />);
    expect(await screen.findByTestId("canvas")).toBeInTheDocument();
    expect(screen.getByRole("slider", { name: "Month" })).toHaveAttribute("aria-valuetext", "2026-08");
    expect(await screen.findByRole("table", { name: "Spending by category, 2026-08" })).toHaveClass(
      "visually-hidden",
    );
    await userEvent.click(screen.getByRole("button", { name: "Reset view" }));
  });

  it("still works with reduced motion", async () => {
    vi.mocked(prefersReducedMotion).mockReturnValue(true);
    render(<App />);
    await userEvent.click(await screen.findByText("2026-06"));
    expect(screen.getByRole("slider")).toHaveAttribute("aria-valuetext", "2026-06");
  });

  it("selects the newest month and refetches the overview when it changes", async () => {
    render(<App />);
    await screen.findByText("$297.99");
    expect(overviewMonths).toEqual(["2026-08"]);
    await userEvent.click(screen.getByText("2026-07"));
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

  it("keeps the keyboard-focus highlight separate from pointer hover", async () => {
    vi.mocked(hasWebGL).mockReturnValue(true);
    render(<App />);
    const row = await screen.findByRole("button", { name: "Show merchants for Dining" });
    act(() => {
      row.focus();
    });
    expect(city?.focused).toBe("Dining");
    act(() => {
      city?.onHover("Groceries");
    });
    act(() => {
      city?.onHover(null);
    });
    expect(city?.focused).toBe("Dining");
    act(() => {
      city?.onSelect("Groceries");
    });
    expect(city?.selected).toBe("Groceries");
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
    expect(screen.getByTestId("vs-average")).toHaveTextContent("▲ up 135% vs average");
    expect(screen.getByRole("img", { name: "Monthly spending by category" })).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Recurring charges" })).toBeInTheDocument();
    expect(await screen.findByRole("combobox", { name: "Category for ZZQX THING" })).toBeInTheDocument();
    expect(await screen.findByRole("table", { name: "Merchants, all categories, 2026-08" })).toBeInTheDocument();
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
    const select = await screen.findByRole("combobox", { name: "Category for ZZQX THING" });
    await screen.findByText("$297.99");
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
    for (const text of [
      "Couldn't load merchants.",
      "Couldn't load trends.",
      "Couldn't load the review queue.",
      "Couldn't load subscriptions.",
    ])
      expect(await screen.findByText(text)).toBeInTheDocument();
    expect(screen.getByText("$297.99")).toBeInTheDocument();
    expect(screen.getByText("Biggest driver: LOBLAWS (1 charges, $200.00).")).toBeInTheDocument();
    expect(screen.queryByText("Couldn't load data.")).not.toBeInTheDocument();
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
    expect(await screen.findByText("No transactions yet. Run: budget import FILE")).toBeInTheDocument();
    expect(screen.queryByRole("slider")).not.toBeInTheDocument();
  });

  it("shows the empty state when the overview is 404", async () => {
    server.use(http.get("*/api/overview", () => new HttpResponse(null, { status: 404 })));
    render(<App />);
    expect(await screen.findByText("No transactions yet. Run: budget import FILE")).toBeInTheDocument();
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
