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

type Rec = Record<string, unknown>;
const isRec = (v: unknown): v is Rec => typeof v === "object" && v !== null && !Array.isArray(v);
const isNum = (v: unknown): v is number => typeof v === "number";
const isStr = (v: unknown): v is string => typeof v === "string";
const isNumOrNull = (v: unknown): v is number | null => v === null || isNum(v);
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
  isNum(v.current_cents) &&
  isNum(v.baseline_cents) &&
  isNumOrNull(v.delta_pct);
const isInsight = (v: unknown): v is Insight => isRec(v) && isStr(v.kind) && isStr(v.text);
const isTrendSeries = (v: unknown): v is TrendSeries =>
  isRec(v) && isCategory(v.category) && arrayOf(isNum)(v.values_cents);
const isMerchantRow = (v: unknown): v is MerchantRow =>
  isRec(v) && isStr(v.merchant) && isNum(v.count) && isNum(v.total_cents);
const isSubscription = (v: unknown): v is Subscription =>
  isRec(v) &&
  isStr(v.merchant) &&
  isNum(v.typical_cents) &&
  isStr(v.cadence) &&
  isStr(v.last_date);
const isReviewItem = (v: unknown): v is ReviewItem =>
  isRec(v) && isStr(v.merchant) && isNum(v.count);

export const isOverview = (v: unknown): v is Overview =>
  isRec(v) &&
  isStr(v.month) &&
  isNum(v.total_cents) &&
  isNumOrNull(v.vs_baseline_pct) &&
  arrayOf(isCategoryDelta)(v.by_category) &&
  arrayOf(isInsight)(v.insights);
export const isTrends = (v: unknown): v is Trends =>
  isRec(v) && isStringArray(v.months) && arrayOf(isTrendSeries)(v.series);
export const isMerchantRows = arrayOf(isMerchantRow);
export const isSubscriptions = arrayOf(isSubscription);
export const isReviewItems = arrayOf(isReviewItem);
export const isUpdated = (v: unknown): v is { updated: number } => isRec(v) && isNum(v.updated);
