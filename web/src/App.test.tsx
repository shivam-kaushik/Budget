import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import months from "./api/__fixtures__/months.json";
import overview from "./api/__fixtures__/overview.json";
import subscriptions from "./api/__fixtures__/subscriptions.json";
import App from "./App";
import { hasWebGL, prefersDark, prefersReducedMotion } from "./lib/env";

vi.mock("./lib/env", () => ({
  hasWebGL: vi.fn(() => false),
  prefersReducedMotion: vi.fn(() => false),
  prefersDark: vi.fn(() => false),
}));
// jsdom has no WebGL: stand the Canvas in with a div; SpendingCity is tested with the test renderer.
vi.mock("@react-three/fiber", async (orig) => ({
  ...(await orig<typeof import("@react-three/fiber")>()),
  Canvas: () => <div data-testid="canvas" />,
}));

const server = setupServer();
const overviewMonths: string[] = [];
const ok = () => {
  overviewMonths.length = 0;
  server.use(
    http.get("*/api/months", () => HttpResponse.json(months)),
    http.get("*/api/subscriptions", () => HttpResponse.json(subscriptions)),
    http.get("*/api/overview", ({ request }) => {
      const month = new URL(request.url).searchParams.get("month") ?? "";
      overviewMonths.push(month);
      return HttpResponse.json({ ...overview, month, total_cents: month === "2026-08" ? 29799 : 100 });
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
    const table = await screen.findByRole("table");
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
    expect(await screen.findByRole("table")).toHaveClass("visually-hidden");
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

  it("stores the selected category from the table", async () => {
    render(<App />);
    const btn = await screen.findByRole("button", { name: "Show merchants for Dining" });
    await userEvent.click(btn);
    expect(btn).toHaveAttribute("aria-pressed", "true");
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
