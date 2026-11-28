// Mirrors Python fmt_cents (src/budget/money.py); integer cents only.
export function fmtCents(cents: number): string {
  if (!Number.isInteger(cents)) throw new RangeError("cents must be an integer");
  const abs = Math.abs(cents);
  const dollars = Math.trunc(abs / 100)
    .toString()
    .replace(/\B(?=(\d{3})+$)/g, ",");
  return `${cents < 0 ? "-" : ""}$${dollars}.${String(abs % 100).padStart(2, "0")}`;
}
