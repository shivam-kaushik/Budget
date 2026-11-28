"""Rule-based insight sentences built on analytics."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

import pandas as pd

from budget.analytics import recurring, spikes, top_merchants
from budget.money import fmt_cents

_MONTHLY_FACTOR = {
    "weekly": Fraction(52, 12),
    "monthly": Fraction(1),
    "yearly": Fraction(1, 12),
}


@dataclass(frozen=True)
class Insight:
    kind: Literal["spike", "driver", "recurring"]
    text: str


def build_insights(df: pd.DataFrame, month: str) -> list[Insight]:
    out: list[Insight] = []
    for s in spikes(df, month).to_dict("records"):
        cat = str(s["category"])
        cur, base = (
            fmt_cents(int(s["current_cents"])),
            fmt_cents(int(s["baseline_cents"])),
        )
        out.append(
            Insight(
                "spike",
                f"{cat} is {cur} this month, {s['delta_pct']}% "
                f"above your 3-month average ({base}).",
            )
        )
        top = top_merchants(df[df["category"] == cat], month, 1).iloc[0]
        out.append(
            Insight(
                "driver",
                f"Biggest driver: {top.merchant} ({top['count']} charges, "
                f"{fmt_cents(int(top.total_cents))}).",
            )
        )
    rec = recurring(df)
    if not rec.empty:
        total = Fraction(0)
        for cadence, typical in zip(rec["cadence"], rec["typical_cents"], strict=True):
            total += _MONTHLY_FACTOR[str(cadence)] * int(typical)
        cents = int(total + Fraction(1, 2))  # half-up; total is never negative
        out.append(
            Insight(
                "recurring",
                f"You have {len(rec)} recurring charges totalling "
                f"{fmt_cents(cents)}/month.",
            )
        )
    return out
