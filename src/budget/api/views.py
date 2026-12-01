"""Pure view-models for the JSON API: plain dicts, money as int cents."""

import sqlite3
from decimal import Decimal
from pathlib import Path
from typing import Any

import pandas as pd

from budget.analytics import (
    _half_up,
    compare_to_baseline,
    month_total_cents,
    monthly_by_category,
    recurring,
    top_merchants,
)
from budget.categorize.rules import save_user_rule
from budget.insights import build_insights
from budget.models import Category
from budget.store.db import (
    month_txns,
    set_category,
    set_txn_category,
    uncategorized_merchants,
)


def months(df: pd.DataFrame) -> list[str]:
    return sorted({str(m) for m in df["month"]}, reverse=True)


def overview(df: pd.DataFrame, month: str) -> dict[str, Any]:
    cmp = compare_to_baseline(df, month)
    total, base = month_total_cents(df, month), int(cmp["baseline_cents"].sum())
    return {
        "month": month,
        "total_cents": total,
        "vs_baseline_pct": _half_up(Decimal(total - base) / base * 100)
        if base
        else None,
        "by_category": [
            {
                "category": str(r["category"]),
                "current_cents": int(r["current_cents"]),
                "baseline_cents": int(r["baseline_cents"]),
                "delta_pct": None if r["delta_pct"] is None else int(r["delta_pct"]),
            }
            for r in cmp.to_dict("records")
        ],
        "insights": [
            {"kind": i.kind, "text": i.text} for i in build_insights(df, month)
        ],
    }


def trends(df: pd.DataFrame) -> dict[str, Any]:
    m = monthly_by_category(df)
    return {
        "months": [str(x) for x in m.index],
        "series": [
            {"category": str(c), "values_cents": [int(v) for v in m[c]]}
            for c in m.columns
        ],
    }


def merchants(
    df: pd.DataFrame, month: str, category: str | None
) -> list[dict[str, Any]]:
    if category is not None:
        df = df[df["category"] == category]
    return [
        {
            "merchant": str(r["merchant"]),
            "total_cents": int(r["total_cents"]),
            "count": int(r["count"]),
        }
        for r in top_merchants(df, month).to_dict("records")
    ]


def subscriptions(df: pd.DataFrame) -> list[dict[str, Any]]:
    return [
        {
            "merchant": str(r["merchant"]),
            "typical_cents": int(r["typical_cents"]),
            "cadence": str(r["cadence"]),
            "last_date": r["last_date"].isoformat(),
        }
        for r in recurring(df).to_dict("records")
    ]


def review_queue(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [{"merchant": m, "count": n} for m, n in uncategorized_merchants(conn)]


def apply_review(
    conn: sqlite3.Connection, rules_path: Path, merchant: str, category: Category
) -> dict[str, int]:
    # Rule first: a failed rules write must leave the DB untouched.
    save_user_rule(rules_path, merchant, category)
    updated = set_category(conn, merchant, category)
    return {"updated": updated}


def transactions(conn: sqlite3.Connection, month: str) -> list[dict[str, Any]]:
    return [
        {"id": i, "date": d, "description": desc, "amount_cents": a, "category": c}
        for i, d, desc, a, c in month_txns(conn, month)
    ]


def apply_txn_category(
    conn: sqlite3.Connection, txn_id: str, category: Category
) -> dict[str, int]:
    return {"updated": set_txn_category(conn, txn_id, category)}
