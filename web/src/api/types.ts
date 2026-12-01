export const CATEGORIES = [
  "Groceries",
  "Dining",
  "Transit",
  "Car/Gas",
  "Shopping",
  "Entertainment",
  "Subscriptions",
  "Bills",
  "Travel",
  "Health",
  "Transfers",
  "Card payment",
  "Uncategorized",
] as const;
export type Category = (typeof CATEGORIES)[number];
// Mirrors Python models.SPENDING_EXCLUDED: moves money, not spending.
export const SPENDING_EXCLUDED: readonly Category[] = ["Transfers", "Card payment"];

export interface CategoryDelta {
  category: Category;
  current_cents: number;
  baseline_cents: number;
  delta_pct: number | null;
}
export interface Insight {
  kind: string;
  text: string;
}
export interface Overview {
  month: string;
  total_cents: number;
  vs_baseline_pct: number | null;
  by_category: CategoryDelta[];
  insights: Insight[];
}
export interface TrendSeries {
  category: Category;
  values_cents: number[];
}
export interface Trends {
  months: string[];
  series: TrendSeries[];
}
export interface MerchantRow {
  merchant: string;
  count: number;
  total_cents: number;
}
export interface Transaction {
  id: string;
  date: string;
  description: string;
  amount_cents: number;
  category: Category;
}
export interface Subscription {
  merchant: string;
  typical_cents: number;
  cadence: string;
  last_date: string;
}
export interface ReviewItem {
  merchant: string;
  count: number;
}
export interface ImportResult {
  source: string;
  parsed: number;
  added: number;
  duplicates: number;
  pending_skipped: number;
  overlap: boolean;
  uncategorized: number;
  removed: Record<string, number>;
}

type Rec = Record<string, unknown>;
const isRec = (v: unknown): v is Rec => typeof v === "object" && v !== null && !Array.isArray(v);
const isInt = (v: unknown): v is number => Number.isInteger(v);
const isStr = (v: unknown): v is string => typeof v === "string";
const isPctOrNull = (v: unknown): v is number | null =>
  v === null || (typeof v === "number" && Number.isFinite(v));
const arrayOf =
  <T>(item: (v: unknown) => v is T) =>
  (v: unknown): v is T[] =>
    Array.isArray(v) && v.every(item);

export const isStringArray = arrayOf(isStr);
export const isCategory = (v: unknown): v is Category =>
  isStr(v) && (CATEGORIES as readonly string[]).includes(v);

const isCategoryDelta = (v: unknown): v is CategoryDelta =>
  isRec(v) &&
  isCategory(v.category) &&
  isInt(v.current_cents) &&
  isInt(v.baseline_cents) &&
  isPctOrNull(v.delta_pct);
const isInsight = (v: unknown): v is Insight => isRec(v) && isStr(v.kind) && isStr(v.text);
const isTrendSeries = (v: unknown): v is TrendSeries =>
  isRec(v) && isCategory(v.category) && arrayOf(isInt)(v.values_cents);
const isMerchantRow = (v: unknown): v is MerchantRow =>
  isRec(v) && isStr(v.merchant) && isInt(v.count) && isInt(v.total_cents);
const isTransaction = (v: unknown): v is Transaction =>
  isRec(v) &&
  isStr(v.id) &&
  isStr(v.date) &&
  isStr(v.description) &&
  isInt(v.amount_cents) &&
  isCategory(v.category);
const isSubscription = (v: unknown): v is Subscription =>
  isRec(v) &&
  isStr(v.merchant) &&
  isInt(v.typical_cents) &&
  isStr(v.cadence) &&
  isStr(v.last_date);
const isReviewItem = (v: unknown): v is ReviewItem =>
  isRec(v) && isStr(v.merchant) && isInt(v.count);

export const isOverview = (v: unknown): v is Overview =>
  isRec(v) &&
  isStr(v.month) &&
  isInt(v.total_cents) &&
  isPctOrNull(v.vs_baseline_pct) &&
  arrayOf(isCategoryDelta)(v.by_category) &&
  arrayOf(isInsight)(v.insights);
export const isTrends = (v: unknown): v is Trends =>
  isRec(v) && isStringArray(v.months) && arrayOf(isTrendSeries)(v.series);
export const isMerchantRows = arrayOf(isMerchantRow);
export const isTransactions = arrayOf(isTransaction);
export const isSubscriptions = arrayOf(isSubscription);
export const isReviewItems = arrayOf(isReviewItem);
export const isUpdated = (v: unknown): v is { updated: number } => isRec(v) && isInt(v.updated);
export const isImportResult = (v: unknown): v is ImportResult =>
  isRec(v) &&
  isStr(v.source) &&
  isInt(v.parsed) &&
  isInt(v.added) &&
  isInt(v.duplicates) &&
  isInt(v.pending_skipped) &&
  typeof v.overlap === "boolean" &&
  isInt(v.uncategorized) &&
  isRec(v.removed) &&
  Object.values(v.removed).every(isInt);
