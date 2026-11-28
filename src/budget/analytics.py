"""Pure spending analytics over a transactions DataFrame (money = int64 cents)."""

import itertools
import statistics
from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal

import pandas as pd

from budget.models import SPENDING_EXCLUDED, CleanTxn

_FRAME_COLS = [
    "date",
    "month",
    "description",
    "merchant",
    "amount_cents",
    "category",
    "source",
]
_BASELINE_COLS = ["category", "current_cents", "baseline_cents", "delta_pct"]
_RECURRING_COLS = ["merchant", "typical_cents", "cadence", "last_date"]
_EXCLUDED = {str(c) for c in SPENDING_EXCLUDED}
_CADENCES = [("weekly", 6, 8), ("monthly", 25, 35), ("yearly", 360, 370)]


def _half_up(x: Decimal) -> int:
    return int(x.quantize(Decimal(1), ROUND_HALF_UP))


def to_frame(txns: Sequence[CleanTxn]) -> pd.DataFrame:
    df = pd.DataFrame(
        {
            "date": pd.to_datetime([t.date for t in txns]),
            "description": [t.description for t in txns],
            "merchant": [t.merchant for t in txns],
            "amount_cents": pd.Series([t.amount_cents for t in txns], dtype="int64"),
            "category": [str(t.category) for t in txns],
            "source": [t.source for t in txns],
        }
    )
    df["month"] = df["date"].dt.strftime("%Y-%m")
    return df[_FRAME_COLS]


def spending(df: pd.DataFrame) -> pd.DataFrame:
    return df[~df["category"].isin(_EXCLUDED)]


def month_total_cents(df: pd.DataFrame, month: str) -> int:
    """Net spending for a month; refunds offset charges (shared by CLI and API)."""
    sp = spending(df)
    return int(sp.loc[sp["month"] == month, "amount_cents"].sum())


def monthly_by_category(df: pd.DataFrame) -> pd.DataFrame:
    sp = spending(df)
    if sp.empty:
        return pd.DataFrame(index=pd.Index([], name="month"))
    return (
        sp.groupby(["month", "category"])["amount_cents"]
        .sum()
        .unstack(fill_value=0)
        .sort_index()
    )


def compare_to_baseline(df: pd.DataFrame, month: str, window: int = 3) -> pd.DataFrame:
    if window < 1:
        raise ValueError("window must be >= 1")
    monthly = monthly_by_category(df)
    prior = [m for m in monthly.index[monthly.sum(axis=1) != 0] if m < month]
    prior = prior[-window:]
    rows = []
    for cat in monthly.columns:
        cur = int(monthly[cat].get(month, 0))
        total = int(monthly.loc[prior, cat].sum()) if prior else 0
        base = _half_up(Decimal(total) / len(prior)) if prior else 0
        if cur or base:
            pct = _half_up(Decimal(cur - base) / Decimal(base) * 100) if base else None
            rows.append((str(cat), cur, base, pct))
    rows.sort(key=lambda r: (-r[1], r[0]))
    return pd.DataFrame(
        {
            "category": pd.Series([r[0] for r in rows], dtype=object),
            "current_cents": pd.Series([r[1] for r in rows], dtype="int64"),
            "baseline_cents": pd.Series([r[2] for r in rows], dtype="int64"),
            "delta_pct": pd.Series([r[3] for r in rows], dtype=object),
        }
    )[_BASELINE_COLS]


def top_merchants(
    df: pd.DataFrame, month: str | None = None, n: int = 10
) -> pd.DataFrame:
    sp = spending(df)
    if month is not None:
        sp = sp[sp["month"] == month]
    g = (
        sp.groupby("merchant")["amount_cents"]
        .agg(total_cents="sum", count="count")
        .reset_index()
    )
    g = g.sort_values(["total_cents", "merchant"], ascending=[False, True])
    return g.head(n).reset_index(drop=True)[["merchant", "total_cents", "count"]]


def recurring(df: pd.DataFrame) -> pd.DataFrame:
    sp = spending(df)
    rows = []
    for merchant, g in sp[sp["amount_cents"] > 0].groupby("merchant"):
        amounts = sorted(int(a) for a in g["amount_cents"])
        if len(amounts) < 3:
            continue
        # twice the median keeps half-cent medians exact in integer arithmetic
        med2 = amounts[(len(amounts) - 1) // 2] + amounts[len(amounts) // 2]
        if any(abs(2 * a - med2) * 10 > med2 for a in amounts):
            continue
        dates = sorted(g["date"].dt.date)
        gap = statistics.median((b - a).days for a, b in itertools.pairwise(dates))
        cadence = next((c for c, lo, hi in _CADENCES if lo <= gap <= hi), None)
        if cadence:
            rows.append((str(merchant), (med2 + 1) // 2, cadence, dates[-1]))
    rows.sort(key=lambda r: r[0])
    return pd.DataFrame(
        {
            "merchant": pd.Series([r[0] for r in rows], dtype=object),
            "typical_cents": pd.Series([r[1] for r in rows], dtype="int64"),
            "cadence": pd.Series([r[2] for r in rows], dtype=object),
            "last_date": pd.Series([r[3] for r in rows], dtype=object),
        }
    )[_RECURRING_COLS]


def spikes(df: pd.DataFrame, month: str) -> pd.DataFrame:
    c = compare_to_baseline(df, month)
    cur, base = c["current_cents"], c["baseline_cents"]
    return c[(base > 0) & (cur * 100 >= base * 130) & (cur - base >= 5000)].reset_index(
        drop=True
    )


__all__ = [
    "compare_to_baseline",
    "monthly_by_category",
    "recurring",
    "spending",
    "spikes",
    "to_frame",
    "top_merchants",
]
