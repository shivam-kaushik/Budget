import {
  isImportResult,
  isMerchantRows,
  type ImportResult,
  isOverview,
  isReviewItems,
  isStringArray,
  isSubscriptions,
  isTransactions,
  isTrends,
  isUpdated,
  type Category,
  type MerchantRow,
  type Overview,
  type ReviewItem,
  type Subscription,
  type Transaction,
  type Trends,
} from "./types";

export class ApiError extends Error {
  readonly status: number;
  // Only set by postImport: the server's 422 text names a row and a kind, never statement text.
  readonly detail: string | undefined;
  constructor(status: number, detail?: string) {
    super(`request failed (${String(status)})`); // never include the body (privacy)
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function parse<T>(res: Response, guard: (v: unknown) => v is T): Promise<T> {
  if (!res.ok) throw new ApiError(res.status);
  const body: unknown = await res.json();
  if (!guard(body)) throw new ApiError(0);
  return body;
}

const ACCEPT = { Accept: "application/json" };
const get = async <T>(path: string, guard: (v: unknown) => v is T) =>
  parse(await fetch(path, { headers: ACCEPT }), guard);

export const getMonths = () => get("/api/months", isStringArray);
export const getTrends = (): Promise<Trends> => get("/api/trends", isTrends);
export const getSubscriptions = (): Promise<Subscription[]> =>
  get("/api/subscriptions", isSubscriptions);
export const getReview = (): Promise<ReviewItem[]> => get("/api/review", isReviewItems);

export async function getOverview(month: string): Promise<Overview | null> {
  const res = await fetch(`/api/overview?${new URLSearchParams({ month }).toString()}`, {
    headers: ACCEPT,
  });
  return res.status === 404 ? null : parse(res, isOverview);
}

export function getMerchants(month: string, category?: Category): Promise<MerchantRow[]> {
  const q = new URLSearchParams({ month });
  if (category !== undefined) q.set("category", category);
  return get(`/api/merchants?${q.toString()}`, isMerchantRows);
}

export const getTransactions = (month: string): Promise<Transaction[]> =>
  get(`/api/transactions?${new URLSearchParams({ month }).toString()}`, isTransactions);

export async function postTransactionCategory(
  id: string,
  category: Category,
): Promise<{ updated: number }> {
  const res = await fetch("/api/transactions/category", {
    method: "POST",
    headers: { ...ACCEPT, "Content-Type": "application/json" },
    body: JSON.stringify({ id, category }),
  });
  return parse(res, isUpdated);
}

export async function postReview(
  merchant: string,
  category: Category,
): Promise<{ updated: number }> {
  const res = await fetch("/api/review", {
    method: "POST",
    headers: { ...ACCEPT, "Content-Type": "application/json" },
    body: JSON.stringify({ merchant, category }),
  });
  return parse(res, isUpdated);
}

export async function postImport(file: File): Promise<ImportResult> {
  const res = await fetch("/api/import", {
    method: "POST",
    headers: { ...ACCEPT, "Content-Type": "application/octet-stream" },
    body: file,
  });
  if (res.status === 422 || res.status === 413) {
    const body = (await res.json().catch(() => null)) as { detail?: unknown } | null;
    throw new ApiError(res.status, typeof body?.detail === "string" ? body.detail : undefined);
  }
  return parse(res, isImportResult);
}
