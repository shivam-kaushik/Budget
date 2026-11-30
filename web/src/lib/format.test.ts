import { monthLabel } from "./format";

test("formats a month as a long label", () => {
  expect(monthLabel("2026-08")).toBe("August 2026");
  expect(monthLabel("2026-01")).toBe("January 2026");
});

test("returns anything else unchanged", () => {
  expect(monthLabel("")).toBe("");
  expect(monthLabel("2026-13")).toBe("2026-13");
});
