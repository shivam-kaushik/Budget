import datetime as dt
import itertools

import pandas as pd
import pytest
from factories import fake_txns
from hypothesis import given
from hypothesis import strategies as st

from budget.analytics import (
    compare_to_baseline,
    month_total_cents,
    monthly_by_category,
    recurring,
    spending,
    spikes,
    to_frame,
    top_merchants,
)
from budget.models import SPENDING_EXCLUDED, Category, CleanTxn

COLS = [
    "date",
    "month",
    "description",
    "merchant",
    "amount_cents",
    "category",
    "source",
]
G, D = Category.GROCERIES, Category.DINING


_ids = itertools.count()


def tx(d: str, cents: int, cat: Category = G, merchant: str = "M") -> CleanTxn:
    return CleanTxn(
        f"id{next(_ids)}", "s", dt.date.fromisoformat(d), "desc", merchant, cents, cat
    )


def frame(*txns: CleanTxn) -> pd.DataFrame:
    return to_frame(list(txns))


def test_to_frame_empty_has_columns() -> None:
    df = to_frame([])
    assert list(df.columns) == COLS
    assert len(df) == 0


def test_to_frame_columns_and_month() -> None:
    df = frame(tx("2026-03-05", 1234))
    assert list(df.columns) == COLS
    assert df["month"].iloc[0] == "2026-03"
    assert df["amount_cents"].dtype == "int64"
    assert df["category"].iloc[0] == "Groceries"


def test_spending_excludes_transfers_and_payments() -> None:
    df = frame(
        tx("2026-03-01", 100),
        tx("2026-03-01", 200, Category.TRANSFERS),
        tx("2026-03-01", 300, Category.CARD_PAYMENT),
    )
    assert spending(df)["amount_cents"].tolist() == [100]


def test_monthly_by_category_values() -> None:
    df = frame(
        tx("2026-01-05", 1000),
        tx("2026-01-20", 500),
        tx("2026-01-21", 700, D),
        tx("2026-03-02", 250, D),
        tx("2026-03-03", -50, G),
        tx("2026-03-04", 9999, Category.TRANSFERS),
    )
    m = monthly_by_category(df)
    assert m.index.tolist() == ["2026-01", "2026-03"]
    assert m.loc["2026-01", "Groceries"] == 1500
    assert m.loc["2026-01", "Dining"] == 700
    assert m.loc["2026-03", "Groceries"] == -50
    assert m.loc["2026-03", "Dining"] == 250
    assert "Transfers" not in m.columns
    assert monthly_by_category(to_frame([])).empty


def _row(out: pd.DataFrame, cat: str) -> pd.Series:  # type: ignore[type-arg]
    return out[out["category"] == cat].iloc[0]


def test_baseline_skips_empty_months() -> None:
    # Feb has only excluded spending -> not counted; baseline = mean(Jan 1000, Mar 2000)
    df = frame(
        tx("2026-01-05", 1000),
        tx("2026-02-05", 5000, Category.TRANSFERS),
        tx("2026-03-05", 2000),
        tx("2026-04-05", 3000),
    )
    r = _row(compare_to_baseline(df, "2026-04"), "Groceries")
    assert (r["current_cents"], r["baseline_cents"], r["delta_pct"]) == (
        3000,
        1500,
        100,
    )


def test_baseline_window_limits_months() -> None:
    df = frame(
        tx("2025-12-05", 9000),
        tx("2026-01-05", 100),
        tx("2026-02-05", 200),
        tx("2026-03-05", 300),
        tx("2026-04-05", 400),
    )
    r = _row(compare_to_baseline(df, "2026-04"), "Groceries")
    assert r["baseline_cents"] == 200
    assert r["delta_pct"] == 100


def test_baseline_partial_window() -> None:
    df = frame(tx("2026-01-05", 1000), tx("2026-02-05", 1100))
    r = _row(compare_to_baseline(df, "2026-02"), "Groceries")
    assert (r["baseline_cents"], r["delta_pct"]) == (1000, 10)


def test_baseline_zero_delta_none() -> None:
    df = frame(tx("2026-01-05", 1000, D), tx("2026-02-05", 700))
    out = compare_to_baseline(df, "2026-02")
    r = _row(out, "Groceries")
    assert (r["current_cents"], r["baseline_cents"]) == (700, 0)
    assert r["delta_pct"] is None
    d = _row(out, "Dining")  # baseline only, current 0
    assert (d["current_cents"], d["baseline_cents"], d["delta_pct"]) == (0, 1000, -100)
    assert out["category"].tolist() == ["Groceries", "Dining"]


def test_baseline_rounding_half_up() -> None:
    df = frame(tx("2026-01-05", 100), tx("2026-02-05", 101), tx("2026-03-05", 1))
    r = _row(compare_to_baseline(df, "2026-03"), "Groceries")
    assert r["baseline_cents"] == 101  # 100.5 -> 101
    assert r["delta_pct"] == -99  # (1-101)/101*100 = -99.0099


def test_baseline_delta_rounds_half_up() -> None:
    df = frame(tx("2026-01-05", 200), tx("2026-02-05", 201))
    r = _row(compare_to_baseline(df, "2026-02"), "Groceries")
    assert r["delta_pct"] == 1  # 0.5% -> 1


def test_baseline_no_data_for_month_or_prior() -> None:
    assert compare_to_baseline(to_frame([]), "2026-01").empty
    assert list(compare_to_baseline(to_frame([]), "2026-01").columns) == [
        "category",
        "current_cents",
        "baseline_cents",
        "delta_pct",
    ]
    df = frame(tx("2026-01-05", 1000))
    out = compare_to_baseline(df, "2026-05")  # month absent
    assert out["current_cents"].tolist() == [0]
    assert out["baseline_cents"].tolist() == [1000]


def test_baseline_tie_sorted_by_name() -> None:
    df = frame(tx("2026-02-05", 5, D), tx("2026-02-06", 5, G))
    assert compare_to_baseline(df, "2026-02")["category"].tolist() == [
        "Dining",
        "Groceries",
    ]


def test_top_merchants_month_filter() -> None:
    df = frame(
        tx("2026-01-05", 100, merchant="A"),
        tx("2026-02-05", 300, merchant="B"),
        tx("2026-02-06", 100, merchant="A"),
        tx("2026-02-07", 100, merchant="A"),
        tx("2026-02-08", 900, Category.TRANSFERS, merchant="X"),
    )
    out = top_merchants(df, "2026-02")
    assert out.to_dict("records") == [
        {"merchant": "B", "total_cents": 300, "count": 1},
        {"merchant": "A", "total_cents": 200, "count": 2},
    ]
    assert top_merchants(df)["total_cents"].tolist() == [300, 300]
    assert top_merchants(df)["merchant"].tolist() == ["A", "B"]  # tie by name


def test_top_merchants_n() -> None:
    df = frame(*[tx("2026-01-05", 10 * (i + 1), merchant=f"M{i}") for i in range(5)])
    out = top_merchants(df, n=2)
    assert out["merchant"].tolist() == ["M4", "M3"]
    assert list(top_merchants(to_frame([])).columns) == [
        "merchant",
        "total_cents",
        "count",
    ]


def _series(
    days: list[str], amounts: list[int], merchant: str = "NETFLIX"
) -> list[CleanTxn]:
    return [
        tx(d, a, Category.SUBSCRIPTIONS, merchant)
        for d, a in zip(days, amounts, strict=True)
    ]


def test_recurring_monthly_netflix() -> None:
    df = frame(*_series(["2026-01-05", "2026-02-05", "2026-03-07"], [1699, 1699, 1799]))
    out = recurring(df)
    assert out.to_dict("records") == [
        {
            "merchant": "NETFLIX",
            "typical_cents": 1699,
            "cadence": "monthly",
            "last_date": dt.date(2026, 3, 7),
        }
    ]
    assert isinstance(out["last_date"].iloc[0], dt.date)


def test_recurring_weekly() -> None:
    df = frame(*_series(["2026-01-01", "2026-01-08", "2026-01-15"], [1000, 1000, 1000]))
    assert recurring(df)["cadence"].tolist() == ["weekly"]


def test_recurring_yearly() -> None:
    df = frame(*_series(["2023-03-01", "2024-02-29", "2025-03-01"], [5000, 5000, 5000]))
    assert recurring(df)["cadence"].tolist() == ["yearly"]


def test_recurring_typical_rounds_half_up() -> None:
    df = frame(
        *_series(
            ["2026-01-01", "2026-02-01", "2026-03-04", "2026-04-04"],
            [1000, 1001, 1001, 1000],
        )
    )
    assert recurring(df)["typical_cents"].tolist() == [1001]  # median 1000.5


def test_recurring_rejects_two_occurrences() -> None:
    df = frame(*_series(["2026-01-05", "2026-02-05"], [100, 100]))
    out = recurring(df)
    assert out.empty
    assert list(out.columns) == ["merchant", "typical_cents", "cadence", "last_date"]


def test_recurring_rejects_amount_variance_over_10pct() -> None:
    df = frame(*_series(["2026-01-05", "2026-02-05", "2026-03-05"], [1000, 1000, 1101]))
    assert recurring(df).empty


def test_recurring_accepts_exactly_10pct() -> None:
    df = frame(*_series(["2026-01-05", "2026-02-05", "2026-03-05"], [1000, 1000, 1100]))
    assert len(recurring(df)) == 1


def test_recurring_rejects_irregular_gaps() -> None:
    df = frame(*_series(["2026-01-01", "2026-01-12", "2026-03-20"], [100, 100, 100]))
    assert recurring(df).empty


def test_recurring_ignores_credits_and_excluded() -> None:
    d = ["2026-01-05", "2026-02-05", "2026-03-05"]
    credits = frame(*_series(d, [-100, -100, -100]))
    assert recurring(credits).empty
    ex = frame(*[tx(x, 100, Category.TRANSFERS, "T") for x in d])
    assert recurring(ex).empty


def test_recurring_sorted_by_merchant() -> None:
    d = ["2026-01-05", "2026-02-05", "2026-03-05"]
    df = frame(*_series(d, [100] * 3, "ZED"), *_series(d, [100] * 3, "ABC"))
    assert recurring(df)["merchant"].tolist() == ["ABC", "ZED"]


@pytest.mark.parametrize(
    ("base", "cur", "is_spike"),
    [
        (20000, 26000, True),  # +30%, +$60
        (20000, 25800, False),  # +29%
        (2000, 4000, False),  # +100% but +$20
        (20000, 25000, False),  # +25%, +$50
        (10000, 15000, True),  # +50%, exactly +$50
    ],
)
def test_spikes_both_thresholds(base: int, cur: int, is_spike: bool) -> None:
    df = frame(tx("2026-01-05", base), tx("2026-02-05", cur))
    out = spikes(df, "2026-02")
    assert (out["category"].tolist() == ["Groceries"]) is is_spike
    assert list(out.columns) == [
        "category",
        "current_cents",
        "baseline_cents",
        "delta_pct",
    ]


def _clean(fakes: list, cats: list[Category]) -> list[CleanTxn]:  # type: ignore[type-arg]
    return [
        CleanTxn(f"i{i}", "s", f.date, "d", f.merchant, f.amount_cents, c)
        for i, (f, c) in enumerate(zip(fakes, cats, strict=True))
    ]


@st.composite
def clean_txns(draw: st.DrawFn, positive: bool = False) -> list[CleanTxn]:
    fakes = draw(fake_txns)
    if positive:
        fakes = [f for f in fakes if f.amount_cents > 0]
    cats = [draw(st.sampled_from(Category)) for _ in fakes]
    return _clean(fakes, cats)


@given(clean_txns())
def test_monthly_total_equals_spending_sum(txns: list[CleanTxn]) -> None:
    df = to_frame(txns)
    expected = sum(t.amount_cents for t in txns if t.category not in SPENDING_EXCLUDED)
    assert int(monthly_by_category(df).to_numpy().sum()) == expected


@given(clean_txns())
def test_excluded_categories_never_in_monthly(txns: list[CleanTxn]) -> None:
    cols = {str(c) for c in monthly_by_category(to_frame(txns)).columns}
    assert not cols & {str(c) for c in SPENDING_EXCLUDED}


@given(clean_txns(positive=True), st.sampled_from(["2024-06", "2025-06", "2026-06"]))
def test_baseline_never_negative_when_all_spend_positive(
    txns: list[CleanTxn], month: str
) -> None:
    out = compare_to_baseline(to_frame(txns), month)
    assert (out["baseline_cents"] >= 0).all()


def test_spikes_zero_baseline_not_a_spike() -> None:
    df = frame(tx("2026-01-05", 1000, D), tx("2026-02-05", 50000))
    assert spikes(df, "2026-02").empty


def test_spikes_empty_frame() -> None:
    out = spikes(to_frame([]), "2026-01")
    assert out.empty
    assert list(out.columns) == [
        "category",
        "current_cents",
        "baseline_cents",
        "delta_pct",
    ]


def test_baseline_window_must_be_positive() -> None:
    with pytest.raises(ValueError, match="window must be >= 1"):
        compare_to_baseline(to_frame([]), "2026-01", window=0)


def _gapped(gap: int) -> pd.DataFrame:
    start = dt.date(2024, 1, 1)
    days = [(start + dt.timedelta(days=gap * i)).isoformat() for i in range(3)]
    return frame(*_series(days, [100, 100, 100]))


@pytest.mark.parametrize(
    ("gap", "cadence"),
    [
        (6, "weekly"),
        (8, "weekly"),
        (25, "monthly"),
        (35, "monthly"),
        (360, "yearly"),
        (370, "yearly"),
        (5, None),
        (9, None),
        (24, None),
        (36, None),
    ],
)
def test_recurring_cadence_edges(gap: int, cadence: str | None) -> None:
    assert recurring(_gapped(gap))["cadence"].tolist() == ([cadence] if cadence else [])


def test_empty_results_keep_column_dtypes() -> None:
    empty = to_frame([])
    assert empty["amount_cents"].dtype == "int64"
    assert monthly_by_category(empty).index.name == "month"
    cmp = compare_to_baseline(empty, "2026-01")
    assert [str(cmp[c].dtype) for c in cmp.columns] == [
        "object",
        "int64",
        "int64",
        "object",
    ]
    rec = recurring(empty)
    assert [str(rec[c].dtype) for c in rec.columns] == [
        "object",
        "int64",
        "object",
        "object",
    ]


def test_baseline_window_of_one_uses_latest_prior_month() -> None:
    df = frame(tx("2026-01-05", 100), tx("2026-02-05", 300), tx("2026-03-05", 50))
    assert compare_to_baseline(df, "2026-03", window=1)["baseline_cents"].tolist() == [
        300
    ]


def test_baseline_window_error_message_exact() -> None:
    with pytest.raises(ValueError, match=r"^window must be >= 1$"):
        compare_to_baseline(to_frame([]), "2026-01", window=0)


def test_baseline_counts_one_cent_prior_month() -> None:
    df = frame(tx("2026-01-05", 1), tx("2026-02-05", 100))
    assert compare_to_baseline(df, "2026-02")["baseline_cents"].tolist() == [1]


def test_top_merchants_default_limit_is_ten() -> None:
    df = frame(*[tx("2026-01-05", 10 + i, merchant=f"M{i:02}") for i in range(11)])
    assert len(top_merchants(df)) == 10


def test_recurring_ignores_zero_amounts_keeps_one_cent() -> None:
    d = ["2026-01-05", "2026-02-05", "2026-03-05"]
    assert recurring(frame(*_series(d, [0, 0, 0]))).empty
    assert recurring(frame(*_series(d, [1, 1, 1])))["typical_cents"].tolist() == [1]


def test_recurring_typical_is_median_of_odd_count() -> None:
    d = ["2026-01-05", "2026-02-05", "2026-03-05"]
    out = recurring(frame(*_series(d, [105, 95, 100])))
    assert out["typical_cents"].tolist() == [100]


def test_spikes_one_cent_baseline_counts() -> None:
    df = frame(tx("2026-01-05", 1), tx("2026-02-05", 6000))
    assert spikes(df, "2026-02")["category"].tolist() == ["Groceries"]


def test_month_total_nets_refunds_and_skips_excluded() -> None:
    df = frame(
        tx("2026-03-01", 1000, D),
        tx("2026-03-02", -3000, G),
        tx("2026-03-03", -9999, Category.CARD_PAYMENT),
        tx("2026-04-01", 500, D),
    )
    assert month_total_cents(df, "2026-03") == -2000
    assert month_total_cents(df, "2030-01") == 0
