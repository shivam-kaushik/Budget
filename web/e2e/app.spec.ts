import { expect, test, type Page } from "@playwright/test";

// Runs against the real API (e2e/seed.py) on a fresh synthetic DB; tests in this file run in
// order and "review apply" mutates the DB, so it stays last.
const ORIGIN = "http://127.0.0.1:8765";
test.describe.configure({ mode: "serial" });

async function ready(page: Page) {
  await page.goto("/");
  await expect(page.getByText("Spent in 2026-08")).toBeVisible();
  await expect(page.getByRole("region", { name: "Review" })).toBeVisible();
  await expect(page.getByRole("img", { name: "Monthly spending by category" })).toBeVisible();
}

test("loads overview for latest month", async ({ page }) => {
  await ready(page);
  await expect(page.locator(".hero-value")).toHaveText("$297.99");
  await expect(page.getByTestId("vs-average")).toHaveText("▲ up 135% vs average");
  await expect(page.getByRole("slider", { name: "Month" })).toHaveAttribute("aria-valuetext", "2026-08");
  await expect(page.getByRole("region", { name: "Insights" }).getByRole("listitem").first()).toHaveText(
    "Groceries is $240.00 this month, 140% above your 3-month average ($100.00).",
  );
});

test("scrubbing months updates total", async ({ page }) => {
  await ready(page);
  await page.getByRole("slider", { name: "Month" }).press("ArrowLeft");
  await expect(page.getByText("Spent in 2026-07")).toBeVisible();
  await expect(page.locator(".hero-value")).toHaveText("$123.99");
  await page.getByText("2026-06", { exact: true }).click();
  await expect(page.locator(".hero-value")).toHaveText("$140.99");
});

test("clicking a tower filters merchants", async ({ page }) => {
  await ready(page);
  await expect(page.getByRole("table", { name: "Merchants, all categories, 2026-08" })).toBeVisible();
  // This project has WebGL: the city must be up (the no-webgl project covers the fallback).
  await expect(page.getByRole("button", { name: "Reset view" })).toBeVisible();
  // The section, not the canvas: the canvas is 300x150 until r3f measures it.
  const box = await page.locator(".city").boundingBox();
  if (!box) throw new Error("city has no box");
  // Groceries is the tallest tower by far; with this seed and the default 1280x720 viewport its
  // shaft sits at about (46%, 30%) of the canvas (see the reduced-motion baseline). Hover first
  // and wait for the pointer cursor, so the scene has rendered and wired its events.
  const [x, y] = [box.x + box.width * 0.465, box.y + box.height * 0.3];
  await expect(async () => {
    await page.mouse.move(x, y - 20);
    await page.mouse.move(x, y);
    expect(await page.evaluate(() => document.body.style.cursor)).toBe("pointer");
  }).toPass();
  await page.mouse.click(x, y);
  const groceries = page.getByRole("table", { name: "Merchants in Groceries, 2026-08" });
  await expect(groceries.getByRole("rowheader")).toHaveText(["LOBLAWS", "FARM BOY"]);
  await page.getByRole("button", { name: "Show all categories" }).click();
  await expect(page.getByRole("table", { name: "Merchants, all categories, 2026-08" })).toBeVisible();
  // Keyboard equivalent: the category table mirrors the towers.
  await page.getByRole("button", { name: "Show merchants for Dining" }).focus();
  await page.keyboard.press("Enter");
  const dining = page.getByRole("table", { name: "Merchants in Dining, 2026-08" });
  await expect(dining.getByRole("rowheader")).toHaveText(["PIZZA PLACE"]);
});

test("reduced-motion snapshot", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await ready(page);
  // Baseline is platform-specific (generated on macOS chromium).
  await expect(page).toHaveScreenshot("reduced-motion.png", { fullPage: true });
});

test("no WebGL shows 2D fallback", async ({ page }) => {
  await ready(page);
  await expect(page.locator("canvas")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Reset view" })).toHaveCount(0);
  const table = page.getByRole("table", { name: "Spending by category, 2026-08" });
  await expect(table).toBeVisible();
  await expect(table).not.toHaveClass(/visually-hidden/);
});

test("no external requests", async ({ page }) => {
  const urls: string[] = [];
  page.on("request", (r) => urls.push(r.url()));
  await ready(page);
  await page.getByRole("slider", { name: "Month" }).press("ArrowLeft");
  await expect(page.getByText("Spent in 2026-07")).toBeVisible();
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
  const queue = page.getByRole("region", { name: "Review" });
  await queue.getByRole("combobox", { name: "Category for ZZQX THING" }).selectOption("Shopping");
  await queue.getByRole("button", { name: "Apply category to ZZQX THING" }).click();
  await expect(queue.getByRole("status")).toHaveText("Updated 2 transactions");
  await expect(queue.getByText("ZZQX THING")).toHaveCount(0);
  await expect(queue.getByText("Nothing to review. Every merchant has a category.")).toBeVisible();
});
