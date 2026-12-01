import { expect, test, type Page } from "@playwright/test";

// Runs against the real API (e2e/seed.py) on a fresh synthetic DB; tests in this file run in
// order and "review apply" mutates the DB, so it stays last.
const ORIGIN = "http://127.0.0.1:8765";
test.describe.configure({ mode: "serial" });

async function ready(page: Page) {
  await page.goto("/");
  await expect(page.getByText("Spent in August 2026", { exact: true })).toBeVisible();
  await expect(page.getByRole("table", { name: "Merchants, all categories, 2026-08" })).toBeVisible();
}

const openTab = (page: Page, name: string) =>
  page.getByRole("navigation", { name: "Sections" }).getByRole("button", { name }).click();

test("each tab shows only its own panel", async ({ page }) => {
  await ready(page);
  await expect(page.getByRole("img", { name: "Monthly spending by category" })).toHaveCount(0);
  await openTab(page, "Trends");
  await expect(page.getByRole("img", { name: "Monthly spending by category" })).toBeVisible();
  await expect(page.getByText("Spent in August 2026", { exact: true })).toHaveCount(0);
  await openTab(page, "Transactions");
  await expect(page.getByRole("table", { name: "Transactions, 2026-08" })).toBeVisible();
  await openTab(page, "Recurring");
  await expect(page.getByRole("table", { name: "Recurring charges" })).toBeVisible();
  await openTab(page, "Review");
  await expect(page.getByRole("region", { name: "Review" })).toBeVisible();
  await openTab(page, "Import");
  await expect(page.getByLabel("Choose statement files")).toBeAttached();
});

test("loads overview for latest month", async ({ page }) => {
  await ready(page);
  await expect(page.locator(".hero-value")).toHaveText("$297.99");
  await expect(page.getByTestId("vs-average")).toHaveText("up 135% vs average");
  await expect(page.getByRole("slider", { name: "Month" })).toHaveAttribute("aria-valuetext", "2026-08");
  await expect(page.getByRole("region", { name: "Insights" }).getByRole("listitem").first()).toHaveText(
    "Groceries is $240.00 this month, 140% above your 3-month average ($100.00).",
  );
});

test("scrubbing months updates total", async ({ page }) => {
  await ready(page);
  await page.getByRole("slider", { name: "Month" }).press("ArrowLeft");
  await expect(page.getByText("Spent in July 2026", { exact: true })).toBeVisible();
  await expect(page.locator(".hero-value")).toHaveText("$123.99");
  await page.getByText("2026-06", { exact: true }).click();
  await expect(page.locator(".hero-value")).toHaveText("$140.99");
});

test("clicking a category bar filters merchants", async ({ page }) => {
  await ready(page);
  await expect(page.getByRole("table", { name: "Merchants, all categories, 2026-08" })).toBeVisible();
  await page.getByRole("button", { name: "Show merchants for Groceries" }).click();
  const groceries = page.getByRole("table", { name: "Merchants in Groceries, 2026-08" });
  await expect(groceries.getByRole("rowheader")).toHaveText(["LOBLAWS", "FARM BOY"]);
  await page.getByRole("button", { name: "Show all categories" }).click();
  await expect(page.getByRole("table", { name: "Merchants, all categories, 2026-08" })).toBeVisible();
  await page.getByRole("button", { name: "Show merchants for Dining" }).focus();
  await page.keyboard.press("Enter");
  const dining = page.getByRole("table", { name: "Merchants in Dining, 2026-08" });
  await expect(dining.getByRole("rowheader")).toHaveText(["PIZZA PLACE"]);
});

test("several files can be chosen at once and each reports its own result", async ({ page }) => {
  await ready(page);
  await openTab(page, "Import");
  await page.getByLabel("Choose statement files").setInputFiles([
    { name: "one.pdf", mimeType: "application/pdf", buffer: Buffer.from("not a statement") },
    { name: "two.csv", mimeType: "text/csv", buffer: Buffer.from("a,b\n1,2\n") },
  ]);
  const files = page.getByRole("region", { name: "Import statements" }).getByRole("listitem");
  await expect(files).toHaveCount(2);
  await expect(files.nth(0)).toContainText("unrecognized statement format");
  await expect(files.nth(1)).toContainText("unrecognized statement format");
  await expect(page.getByText("Add more statements")).toBeVisible();
});

test("reduced-motion snapshot", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await ready(page);
  // Baseline is platform-specific (generated on macOS chromium).
  await expect(page).toHaveScreenshot("reduced-motion.png", { fullPage: true });
});

test("no external requests", async ({ page }) => {
  const urls: string[] = [];
  page.on("request", (r) => urls.push(r.url()));
  await ready(page);
  await page.getByRole("slider", { name: "Month" }).press("ArrowLeft");
  await expect(page.getByText("Spent in July 2026", { exact: true })).toBeVisible();
  await page.waitForLoadState("networkidle");
  expect(urls.length).toBeGreaterThan(0);
  expect(urls.filter((u) => !u.startsWith(ORIGIN))).toEqual([]);
});

test("security headers present", async ({ page }) => {
  const res = await page.goto("/");
  const api = await page.request.get("/api/months");
  for (const headers of [res?.headers() ?? {}, api.headers()]) {
    expect(headers["content-security-policy"]).toBe(
      "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'",
    );
    expect(headers["x-content-type-options"]).toBe("nosniff");
    expect(headers["referrer-policy"]).toBe("no-referrer");
  }
});

test("review apply moves merchant out of queue", async ({ page }) => {
  await ready(page);
  await openTab(page, "Review");
  const queue = page.getByRole("region", { name: "Review" });
  await queue.getByRole("combobox", { name: "Category for ZZQX THING" }).selectOption("Shopping");
  await queue.getByRole("button", { name: "Apply category to ZZQX THING" }).click();
  await expect(queue.getByRole("status")).toHaveText("Updated 2 transactions");
  await expect(queue.getByText("ZZQX THING")).toHaveCount(0);
  await expect(queue.getByText("Nothing to review. Every merchant has a category.")).toBeVisible();
});
