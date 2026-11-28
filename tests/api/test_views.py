import json
from contextlib import closing
from pathlib import Path

import pytest
from factories import API_SEED

from budget.analytics import to_frame
from budget.api import views
from budget.config import Config
from budget.models import Category
from budget.store.db import connect, fetch_txns

DF = to_frame(API_SEED)


def test_months_newest_first() -> None:
    assert views.months(DF) == ["2026-08", "2026-07", "2026-06", "2026-05"]
    assert views.months(to_frame([])) == []


def test_overview_values() -> None:
    out = views.overview(DF, "2026-08")
    assert out == {
        "month": "2026-08",
        "total_cents": 29799,
        # baseline total 10000+1599+833+267 = 12699; 17100/12699 = 134.66%
        "vs_baseline_pct": 135,
        "by_category": [
            {
                "category": "Groceries",
                "current_cents": 24000,
                "baseline_cents": 10000,
                "delta_pct": 140,
            },
            {
                "category": "Dining",
                "current_cents": 3000,
                "baseline_cents": 833,
                "delta_pct": 260,
            },
            {
                "category": "Subscriptions",
                "current_cents": 1599,
                "baseline_cents": 1599,
                "delta_pct": 0,
            },
            {
                "category": "Uncategorized",
                "current_cents": 1200,
                "baseline_cents": 267,
                "delta_pct": 349,
            },
        ],
        "insights": [
            {
                "kind": "spike",
                "text": "Groceries is $240.00 this month, 140% above your "
                "3-month average ($100.00).",
            },
            {"kind": "driver", "text": "Biggest driver: LOBLAWS (1 charges, $200.00)."},
            {
                "kind": "recurring",
                "text": "You have 1 recurring charges totalling $15.99/month.",
            },
        ],
    }
    json.dumps(out)  # JSON-ready: no numpy scalars


def test_overview_no_baseline_pct_none() -> None:
    out = views.overview(DF, "2026-05")
    assert out["total_cents"] == 11599
    assert out["vs_baseline_pct"] is None
    assert all(c["delta_pct"] is None for c in out["by_category"])


def test_trends_shape_and_zero_fill() -> None:
    assert views.trends(DF) == {
        "months": ["2026-05", "2026-06", "2026-07", "2026-08"],
        "series": [
            {"category": "Dining", "values_cents": [0, 2500, 0, 3000]},
            {"category": "Groceries", "values_cents": [10000, 10000, 10000, 24000]},
            {"category": "Subscriptions", "values_cents": [1599, 1599, 1599, 1599]},
            {"category": "Uncategorized", "values_cents": [0, 0, 800, 1200]},
        ],
    }
    assert views.trends(to_frame([])) == {"months": [], "series": []}


def test_merchants_category_filter() -> None:
    assert views.merchants(DF, "2026-08", "Groceries") == [
        {"merchant": "LOBLAWS", "total_cents": 20000, "count": 1},
        {"merchant": "FARM BOY", "total_cents": 4000, "count": 1},
    ]
    assert [m["merchant"] for m in views.merchants(DF, "2026-08", None)] == [
        "LOBLAWS",
        "FARM BOY",
        "PIZZA PLACE",
        "NETFLIX",
        "ZZQX THING",
    ]


def test_subscriptions_shape() -> None:
    out = views.subscriptions(DF)
    assert out == [
        {
            "merchant": "NETFLIX",
            "typical_cents": 1599,
            "cadence": "monthly",
            "last_date": "2026-08-03",
        }
    ]
    json.dumps(out)


def test_review_queue(seeded_cfg: Config) -> None:
    with closing(connect(seeded_cfg.db_path)) as conn:
        assert views.review_queue(conn) == [{"merchant": "ZZQX THING", "count": 2}]


def test_apply_review_updates_db_and_rules(seeded_cfg: Config) -> None:
    with closing(connect(seeded_cfg.db_path)) as conn:
        out = views.apply_review(
            conn, seeded_cfg.rules_path, "ZZQX THING", Category.GROCERIES
        )
        assert out == {"updated": 2}
        assert views.review_queue(conn) == []
        cats = {t.category for t in fetch_txns(conn) if t.merchant == "ZZQX THING"}
    assert cats == {Category.GROCERIES}
    rules = json.loads(Path(seeded_cfg.rules_path).read_text())
    assert rules == {"ZZQX THING": "Groceries"}


def test_apply_review_rules_failure_leaves_db_untouched(
    seeded_cfg: Config, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*a: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(views, "save_user_rule", boom)
    with closing(connect(seeded_cfg.db_path)) as conn:
        with pytest.raises(OSError):
            views.apply_review(
                conn, seeded_cfg.rules_path, "ZZQX THING", Category.GROCERIES
            )
        assert views.review_queue(conn) == [{"merchant": "ZZQX THING", "count": 2}]
