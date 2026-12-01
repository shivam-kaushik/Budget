import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Sidebar, type Tab } from "./Sidebar";

const buttons = () => within(screen.getByRole("navigation", { name: "Sections" })).getAllByRole("button");
const show = (props: { hasData?: boolean; reviewCount?: number; tab?: Tab; onTab?: (t: Tab) => void } = {}) =>
  render(
    <Sidebar
      hasData={props.hasData ?? true}
      reviewCount={props.reviewCount ?? 0}
      tab={props.tab ?? "overview"}
      onTab={props.onTab ?? (() => undefined)}
    />,
  );

test("lists every tab", () => {
  show();
  expect(buttons().map((b) => b.textContent)).toEqual([
    "Overview",
    "Trends",
    "Transactions",
    "Recurring",
    "Review",
    "Import",
  ]);
  expect(screen.queryByLabelText(/to review/)).not.toBeInTheDocument();
});

test("marks the current tab", () => {
  show({ tab: "trends" });
  expect(screen.getByRole("button", { name: "Trends" })).toHaveAttribute("aria-current", "page");
  expect(screen.getByRole("button", { name: "Overview" })).not.toHaveAttribute("aria-current");
});

test("choosing a tab reports it", async () => {
  const onTab = vi.fn();
  show({ onTab });
  await userEvent.click(screen.getByRole("button", { name: "Transactions" }));
  expect(onTab).toHaveBeenCalledWith("transactions");
});

test("with no data only Import is offered", () => {
  show({ hasData: false, tab: "import" });
  expect(buttons().map((b) => b.textContent)).toEqual(["Import"]);
});

test("badges the number waiting for review", () => {
  show({ reviewCount: 3 });
  expect(screen.getByLabelText("3 to review")).toHaveTextContent("3");
});

test("states the privacy promise", () => {
  show();
  expect(screen.getByText(/Nothing is uploaded anywhere/)).toBeInTheDocument();
});
