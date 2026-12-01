"""Pins the API JSON the web app is built against (web/src/api/__fixtures__)."""

import json
import os
from pathlib import Path

import pytest
from factories import CANARIES, api_client, pdf_file
from fastapi.testclient import TestClient

from budget.config import Config
from budget.privacy.guard import find_pii

FIXTURES = Path(__file__).resolve().parents[2] / "web" / "src" / "api" / "__fixtures__"
ROUTES = {
    "categories": "/api/categories",
    "months": "/api/months",
    "overview": "/api/overview?month=2026-08",
    "trends": "/api/trends",
    "merchants": "/api/merchants?month=2026-08",
    "transactions": "/api/transactions?month=2026-08",
    "subscriptions": "/api/subscriptions",
    "review": "/api/review",
}


@pytest.fixture
def client(seeded_cfg: Config) -> TestClient:
    return api_client(seeded_cfg)


@pytest.mark.parametrize("name", sorted(ROUTES))
def test_fixture_matches_api(client: TestClient, name: str) -> None:
    r = client.get(ROUTES[name])
    assert r.status_code == 200
    text = json.dumps(r.json(), sort_keys=True, indent=2) + "\n"
    path = FIXTURES / f"{name}.json"
    if os.environ.get("UPDATE_FIXTURES") == "1":
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    assert path.read_text(encoding="utf-8") == text
    assert find_pii(text, ["QZXCANARY"]) == []
    for v in CANARIES.values():
        assert v not in text


def test_import_fixture_matches_api(api_cfg: Config) -> None:
    pdf = pdf_file([["Jan 5, 2026 SHOP 4.50"]])
    r = api_client(api_cfg).post(
        "/api/import",
        content=pdf,
        headers={"Content-Type": "application/octet-stream"},
    )
    assert r.status_code == 200
    text = json.dumps(r.json(), sort_keys=True, indent=2) + "\n"
    path = FIXTURES / "import.json"
    if os.environ.get("UPDATE_FIXTURES") == "1":
        path.write_text(text, encoding="utf-8")
    assert path.read_text(encoding="utf-8") == text
