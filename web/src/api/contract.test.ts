import categories from "./__fixtures__/categories.json";
import importResult from "./__fixtures__/import.json";
import merchants from "./__fixtures__/merchants.json";
import transactions from "./__fixtures__/transactions.json";
import overview from "./__fixtures__/overview.json";
import review from "./__fixtures__/review.json";
import subscriptions from "./__fixtures__/subscriptions.json";
import trends from "./__fixtures__/trends.json";
import {
  SPENDING_EXCLUDED,
  isCategory,
  isImportResult,
  isMerchantRows,
  isTransactions,
  isOverview,
  isReviewItems,
  isSubscriptions,
  isTrends,
} from "./types";

type Path = (string | number)[];

// Every object key path; arrays are walked via their first element only.
function keyPaths(v: unknown, prefix: Path = []): Path[] {
  if (Array.isArray(v)) return v.length > 0 ? keyPaths(v[0], [...prefix, 0]) : [];
  if (typeof v !== "object" || v === null) return [];
  return Object.entries(v).flatMap(([k, child]) => [[...prefix, k], ...keyPaths(child, [...prefix, k])]);
}

function without(v: unknown, path: Path): unknown {
  const copy = structuredClone(v) as Record<string | number, unknown>;
  let cur = copy;
  for (const p of path.slice(0, -1)) cur = cur[p] as Record<string | number, unknown>;
  // eslint-disable-next-line @typescript-eslint/no-dynamic-delete
  delete cur[path[path.length - 1] as string];
  return copy;
}

const cases: [string, unknown, (v: unknown) => boolean][] = [
  ["overview", overview, isOverview],
  ["trends", trends, isTrends],
  ["merchants", merchants, isMerchantRows],
  ["transactions", transactions, isTransactions],
  ["subscriptions", subscriptions, isSubscriptions],
  ["review", review, isReviewItems],
  ["import", importResult, isImportResult],
];

describe.each(cases)("%s fixture", (_name, fixture, guard) => {
  it("passes its guard", () => {
    expect(guard(fixture)).toBe(true);
  });
  it.each(keyPaths(fixture).map((p) => [p.join(".") , p] as const))("fails without %s", (_k, path) => {
    expect(guard(without(fixture, path))).toBe(false);
  });
});

describe("guard edge cases", () => {
  it("accepts null percentages", () => {
    const o = structuredClone(overview) as { vs_baseline_pct: unknown; by_category: { delta_pct: unknown }[] };
    o.vs_baseline_pct = null;
    o.by_category = o.by_category.map((c) => ({ ...c, delta_pct: null }));
    expect(isOverview(o)).toBe(true);
  });
  it("rejects wrong types and shapes", () => {
    expect(isOverview(null)).toBe(false);
    expect(isOverview({ ...overview, month: 1 })).toBe(false);
    expect(isOverview({ ...overview, vs_baseline_pct: "5" })).toBe(false);
    expect(isOverview({ ...overview, by_category: [null] })).toBe(false);
    expect(isOverview({ ...overview, by_category: [{ ...overview.by_category[0], category: "Nope" }] })).toBe(false);
    expect(isOverview({ ...overview, insights: [{ kind: 1, text: "x" }] })).toBe(false);
    expect(isOverview({ ...overview, by_category: "x" })).toBe(false);
    expect(isOverview({ ...overview, total_cents: Number.NaN })).toBe(false);
    expect(isOverview({ ...overview, vs_baseline_pct: Number.POSITIVE_INFINITY })).toBe(false);
    expect(isSubscriptions([{ ...subscriptions[0], typical_cents: 1.5 }])).toBe(false);
    expect(isMerchantRows([{ ...merchants[0], count: 1.5 }])).toBe(false);
    expect(isMerchantRows([{ ...merchants[0], total_cents: Number.NaN }])).toBe(false);
    expect(isTrends({ ...trends, series: [{ category: "Dining", values_cents: [0.5] }] })).toBe(false);
    expect(isTrends({ ...trends, months: [1] })).toBe(false);
    expect(isTrends({ ...trends, series: [{ category: "Dining", values_cents: ["a"] }] })).toBe(false);
    expect(isMerchantRows({})).toBe(false);
    expect(isSubscriptions([{ ...subscriptions[0], typical_cents: "1" }])).toBe(false);
    expect(isReviewItems([{ merchant: "A", count: "2" }])).toBe(false);
  });
  it("rejects a malformed import result", () => {
    expect(isImportResult({ ...importResult, overlap: 1 })).toBe(false);
    expect(isImportResult({ ...importResult, removed: { card: 1.5 } })).toBe(false);
    expect(isImportResult({ ...importResult, removed: [] })).toBe(false);
    expect(isImportResult({ ...importResult, source: 1 })).toBe(false);
  });
  it("knows all 13 categories", () => {
    expect(categories.every(isCategory)).toBe(true);
    expect(isCategory("Nope")).toBe(false);
    expect(isCategory(3)).toBe(false);
  });
});

test("SPENDING_EXCLUDED mirrors Python models.SPENDING_EXCLUDED", () => {
  expect([...SPENDING_EXCLUDED]).toEqual(["Transfers", "Card payment"]);
});
