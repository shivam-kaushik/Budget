import json
from pathlib import Path

import pytest
from factories import API_SEED, api_client
from fastapi.testclient import TestClient

from budget.analytics import to_frame
from budget.api import views
from budget.config import Config
from budget.models import Category


@pytest.fixture
def client(seeded_cfg: Config) -> TestClient:
    return api_client(seeded_cfg)


@pytest.fixture
def empty(api_cfg: Config) -> TestClient:
    return api_client(api_cfg)


def test_categories(client: TestClient) -> None:
    r = client.get("/api/categories")
    assert r.status_code == 200
    assert r.json() == [c.value for c in Category]
    assert len(r.json()) == 13


def test_months(client: TestClient) -> None:
    assert client.get("/api/months").json() == [
        "2026-08",
        "2026-07",
        "2026-06",
        "2026-05",
    ]


def test_months_empty_db(empty: TestClient) -> None:
    r = empty.get("/api/months")
    assert (r.status_code, r.json()) == (200, [])


def test_overview(client: TestClient) -> None:
    r = client.get("/api/overview", params={"month": "2026-08"})
    assert r.status_code == 200
    assert r.json() == views.overview(to_frame(API_SEED), "2026-08")
    assert r.json()["total_cents"] == 29799
    assert r.json()["vs_baseline_pct"] == 135


def test_overview_absent_month_zeros(client: TestClient) -> None:
    r = client.get("/api/overview", params={"month": "2020-01"})
    assert r.status_code == 200
    assert r.json() == {
        "month": "2020-01",
        "total_cents": 0,
        "vs_baseline_pct": None,
        "by_category": [],
        "insights": [
            {
                "kind": "recurring",
                "text": "You have 1 recurring charges totalling $15.99/month.",
            }
        ],
    }


@pytest.mark.parametrize(
    "month", ["2026-13", "2026-1", "x", "2026-00", "2026-03\n", "", "٢٠٢٦-03"]
)
def test_overview_bad_month_422(client: TestClient, month: str) -> None:
    assert client.get("/api/overview", params={"month": month}).status_code == 422


def test_overview_missing_month_422(client: TestClient) -> None:
    assert client.get("/api/overview").status_code == 422


def test_overview_empty_db_404(empty: TestClient) -> None:
    r = empty.get("/api/overview", params={"month": "2026-08"})
    assert (r.status_code, r.json()) == (404, {"detail": "no data"})


def test_trends(client: TestClient) -> None:
    assert client.get("/api/trends").json() == {
        "months": ["2026-05", "2026-06", "2026-07", "2026-08"],
        "series": [
            {"category": "Dining", "values_cents": [0, 2500, 0, 3000]},
            {"category": "Groceries", "values_cents": [10000, 10000, 10000, 24000]},
            {"category": "Subscriptions", "values_cents": [1599, 1599, 1599, 1599]},
            {"category": "Uncategorized", "values_cents": [0, 0, 800, 1200]},
        ],
    }


def test_merchants(client: TestClient) -> None:
    r = client.get("/api/merchants", params={"month": "2026-08", "category": "Dining"})
    assert r.json() == [{"merchant": "PIZZA PLACE", "total_cents": 3000, "count": 1}]
    r = client.get("/api/merchants", params={"month": "2026-07"})
    assert r.json() == [
        {"merchant": "LOBLAWS", "total_cents": 10000, "count": 1},
        {"merchant": "NETFLIX", "total_cents": 1599, "count": 1},
        {"merchant": "ZZQX THING", "total_cents": 800, "count": 1},
    ]


@pytest.mark.parametrize(
    "params", [{"month": "2026-08", "category": "Nope"}, {"month": "26-08"}, {}]
)
def test_merchants_bad_params_422(client: TestClient, params: dict[str, str]) -> None:
    assert client.get("/api/merchants", params=params).status_code == 422


def test_subscriptions(client: TestClient) -> None:
    assert client.get("/api/subscriptions").json() == [
        {
            "merchant": "NETFLIX",
            "typical_cents": 1599,
            "cadence": "monthly",
            "last_date": "2026-08-03",
        }
    ]


def test_review_queue(client: TestClient) -> None:
    assert client.get("/api/review").json() == [{"merchant": "ZZQX THING", "count": 2}]


@pytest.mark.parametrize(
    "body",
    [
        {"merchant": "ZZQX THING", "category": "Nope"},
        {"merchant": "ZZQX THING", "category": "Uncategorized"},
        {"merchant": "", "category": "Groceries"},
        {"merchant": "   ", "category": "Groceries"},
        {"merchant": "ZZQX THING"},
        {"category": "Groceries"},
    ],
)
def test_post_review_unknown_category_422(
    client: TestClient, seeded_cfg: Config, body: dict[str, str]
) -> None:
    assert client.post("/api/review", json=body).status_code == 422
    assert client.get("/api/review").json() == [{"merchant": "ZZQX THING", "count": 2}]
    assert not seeded_cfg.rules_path.exists()


def test_post_review_ok_recategorizes(client: TestClient, seeded_cfg: Config) -> None:
    r = client.post(
        "/api/review", json={"merchant": "ZZQX THING", "category": "Groceries"}
    )
    assert (r.status_code, r.json()) == (200, {"updated": 2})
    assert client.get("/api/review").json() == []
    rules = json.loads(seeded_cfg.rules_path.read_text())
    assert rules == {"ZZQX THING": "Groceries"}


def test_unexpected_error_is_opaque_500(
    client: TestClient, seeded_cfg: Config, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*a: object) -> None:
        raise RuntimeError("SECRET DETAIL")

    monkeypatch.setattr(views, "months", boom)
    r = client.get("/api/months")
    assert (r.status_code, r.json()) == (500, {"detail": "internal error"})
    assert "SECRET" not in r.text


def test_500_logs_type_and_location_only(
    client: TestClient,
    seeded_cfg: Config,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def boom(*a: object) -> None:
        raise RuntimeError("SECRET DETAIL")

    monkeypatch.setattr(views, "months", boom)
    client.get("/api/months")
    err = capsys.readouterr().err
    assert err.startswith("internal error: RuntimeError at test_routes.py:")
    assert "SECRET" not in err


@pytest.fixture
def static(tmp_path: Path) -> Path:
    d = tmp_path / "dist"
    (d / "assets").mkdir(parents=True)
    (d / "index.html").write_text("<html>INDEX</html>")
    (d / "assets" / "app.js").write_text("console.log(1)")
    return d


def test_static_file_served(seeded_cfg: Config, static: Path) -> None:
    c = api_client(seeded_cfg, static)
    assert c.get("/assets/app.js").text == "console.log(1)"
    assert c.get("/").text == "<html>INDEX</html>"


def test_spa_fallback_serves_index(seeded_cfg: Config, static: Path) -> None:
    r = api_client(seeded_cfg, static).get("/trends/some/deep/link")
    assert (r.status_code, r.text) == (200, "<html>INDEX</html>")


def test_api_unknown_route_404_not_index(seeded_cfg: Config, static: Path) -> None:
    c = api_client(seeded_cfg, static)
    for path in ("/api", "/api/nope", "/api/", "/api/months/extra"):
        r = c.get(path)
        assert (r.status_code, r.json()) == (404, {"detail": "Not Found"})
        assert "INDEX" not in r.text


def test_missing_static_dir_is_api_only(seeded_cfg: Config, tmp_path: Path) -> None:
    c = api_client(seeded_cfg, tmp_path / "nope")
    assert c.get("/").status_code == 404
    assert c.get("/api/months").status_code == 200


def test_static_non_404_errors_not_masked_by_index(
    seeded_cfg: Config, static: Path
) -> None:
    r = api_client(seeded_cfg, static).post("/assets/app.js", json={})
    assert r.status_code == 405
    assert "INDEX" not in r.text


def test_post_review_strips_merchant(client: TestClient) -> None:
    r = client.post(
        "/api/review", json={"merchant": "  ZZQX THING ", "category": "Groceries"}
    )
    assert r.json() == {"updated": 2}


def test_post_review_lone_surrogate_422(client: TestClient, seeded_cfg: Config) -> None:
    r = client.post(
        "/api/review",
        content=b'{"merchant": "\\ud800X", "category": "Groceries"}',
        headers={"Content-Type": "application/json"},
    )
    assert r.status_code == 422
    assert "input" not in r.json()["detail"][0]
    assert not seeded_cfg.rules_path.exists()


def test_transactions_for_month_newest_first(client: TestClient) -> None:
    r = client.get("/api/transactions", params={"month": "2026-08"})
    assert r.status_code == 200
    rows = r.json()
    assert [x["date"] for x in rows] == sorted((x["date"] for x in rows), reverse=True)
    assert len(rows) == 6
    assert {
        "id": "seed12",
        "date": "2026-08-05",
        "description": "ZZQX THING",
        "amount_cents": 1200,
        "category": "Uncategorized",
    } in rows


def test_transactions_bad_month_422(client: TestClient) -> None:
    assert (
        client.get("/api/transactions", params={"month": "2026-13"}).status_code == 422
    )


def test_post_transaction_category_changes_only_that_row(client: TestClient) -> None:
    r = client.post(
        "/api/transactions/category", json={"id": "seed12", "category": "Dining"}
    )
    assert (r.status_code, r.json()) == (200, {"updated": 1})
    cats = {
        x["id"]: x["category"]
        for x in client.get("/api/transactions", params={"month": "2026-08"}).json()
    }
    assert cats["seed12"] == "Dining"
    assert client.get("/api/review").json() == [{"merchant": "ZZQX THING", "count": 1}]


def test_post_transaction_category_can_reset_to_uncategorized(
    client: TestClient,
) -> None:
    body = {"id": "seed07", "category": "Uncategorized"}
    assert client.post("/api/transactions/category", json=body).status_code == 200


def test_post_transaction_category_unknown_id_404(client: TestClient) -> None:
    r = client.post(
        "/api/transactions/category", json={"id": "nope", "category": "Dining"}
    )
    assert r.status_code == 404


def test_post_transaction_category_bad_category_422(client: TestClient) -> None:
    r = client.post(
        "/api/transactions/category", json={"id": "seed12", "category": "Nope"}
    )
    assert r.status_code == 422
