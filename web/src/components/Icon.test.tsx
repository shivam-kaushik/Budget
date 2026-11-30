import { render } from "@testing-library/react";
import { Icon, type IconName } from "./Icon";

const NAMES: IconName[] = [
  "overview", "spending", "trends", "recurring", "review", "import",
  "lock", "file", "check", "x", "up", "down", "spinner",
]; // prettier-ignore

test.each(NAMES)("%s draws one decorative path", (name) => {
  const { container } = render(<Icon name={name} />);
  const svg = container.querySelector("svg");
  expect(svg).toHaveAttribute("aria-hidden", "true");
  expect(svg?.querySelectorAll("path")).toHaveLength(1);
  expect(svg?.querySelector("path")?.getAttribute("d")?.length).toBeGreaterThan(5);
});

test("only the spinner spins, and size is configurable", () => {
  const { container, rerender } = render(<Icon name="spinner" size={14} />);
  expect(container.querySelector("svg")).toHaveClass("icon-spin");
  expect(container.querySelector("svg")).toHaveAttribute("width", "14");
  rerender(<Icon name="check" />);
  expect(container.querySelector("svg")).not.toHaveClass("icon-spin");
  expect(container.querySelector("svg")).toHaveAttribute("width", "18");
});
