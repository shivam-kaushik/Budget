from contextlib import closing
from datetime import date

import pytest
from factories import CANARIES, FakeTxn, amex_csv, api_client, pdf_file
from fastapi.testclient import TestClient

import budget.api.routes as routes
import budget.pipeline
from budget.config import Config
from budget.privacy.scrub import ScrubResult
from budget.store.db import connect, fetch_txns

OCTET = {"Content-Type": "application/octet-stream"}
TXNS = [FakeTxn(date(2026, 3, 1), "COFFEE", 450, None)]
PDF = pdf_file(
    [
        [
            f"CARDMEMBER {CANARIES['name']}",
            f"Account {CANARIES['card']}",
            "Jan 5, 2026 Jan 6, 2026 SHOP " + CANARIES["card"] + " 4.50",
        ]
    ]
)


@pytest.fixture
def client(api_cfg: Config) -> TestClient:
    return api_client(
        Config((CANARIES["name"],), (), api_cfg.db_path, api_cfg.rules_path)
    )


def stored(cfg: Config) -> str:
    with closing(connect(cfg.db_path)) as conn:
        return repr(fetch_txns(conn))


def test_csv_upload(client: TestClient) -> None:
    r = client.post("/api/import", content=amex_csv(TXNS), headers=OCTET)
    assert r.status_code == 200
    body = r.json()
    assert body["source"] == "amex_ca"
    assert body["added"] >= 1
    assert set(body) == {
        "source", "parsed", "added", "duplicates", "pending_skipped",
        "overlap", "uncategorized", "removed",
    }  # fmt: skip
    assert client.get("/api/months").json() != []


def test_pdf_upload_keeps_only_scrubbed_transactions(
    client: TestClient, api_cfg: Config
) -> None:
    r = client.post("/api/import", content=PDF, headers=OCTET)
    assert r.status_code == 200
    body = r.json()
    assert (body["source"], body["parsed"], body["added"]) == ("pdf", 1, 1)
    assert body["removed"] == {"card": 1}
    assert not any(v in r.text for v in CANARIES.values())
    dump = stored(api_cfg)
    assert not any(v in dump for v in CANARIES.values())
    assert "[CARD]" in dump


def test_reupload_adds_nothing(client: TestClient) -> None:
    client.post("/api/import", content=PDF, headers=OCTET)
    body = client.post("/api/import", content=PDF, headers=OCTET).json()
    assert (body["added"], body["duplicates"], body["overlap"]) == (0, 1, True)


@pytest.mark.parametrize("data", [b"", b"not a statement", b"%PDF-1.4 junk"])
def test_unreadable_is_422(client: TestClient, data: bytes) -> None:
    r = client.post("/api/import", content=data, headers=OCTET)
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], str)


def test_pii_leak_aborts_and_stores_nothing(
    client: TestClient, api_cfg: Config, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        budget.pipeline, "scrub", lambda text, terms: ScrubResult(text, frozenset())
    )
    r = client.post("/api/import", content=PDF, headers=OCTET)
    assert r.status_code == 422
    assert "row 1" in r.json()["detail"]
    assert not any(v in r.text for v in CANARIES.values())
    assert stored(api_cfg) == "[]"


def test_too_large_is_413(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(routes, "MAX_UPLOAD", 10)
    r = client.post("/api/import", content=b"x" * 11, headers=OCTET)
    assert r.status_code == 413


def test_at_limit_is_accepted(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(routes, "MAX_UPLOAD", 10)
    assert (
        client.post("/api/import", content=b"x" * 10, headers=OCTET).status_code == 422
    )


def test_foreign_origin_rejected(client: TestClient, api_cfg: Config) -> None:
    r = client.post(
        "/api/import", content=PDF, headers={**OCTET, "Origin": "http://evil.com"}
    )
    assert r.status_code == 403
    assert stored(api_cfg) == "[]"


@pytest.mark.parametrize(
    "ctype", ["application/json", "text/plain", "multipart/form-data"]
)
def test_import_needs_octet_stream(client: TestClient, ctype: str) -> None:
    r = client.post("/api/import", content=PDF, headers={"Content-Type": ctype})
    assert r.status_code == 403


def test_octet_stream_not_accepted_elsewhere(client: TestClient) -> None:
    r = client.post("/api/review", content=b"{}", headers=OCTET)
    assert r.status_code == 403


def test_second_card_import_keeps_first_cards_rows(client: TestClient) -> None:
    from factories import rogers_csv

    amex = [
        FakeTxn(date(2026, 7, d), f"STORE {w}", 1000 + d, None)
        for d, w in enumerate("ABCDEFGHIJ", 1)
    ]
    rog = [
        FakeTxn(date(2026, 7, 5), "ROG ONE", 700, None),
        FakeTxn(date(2026, 7, 9), "ROG TWO", 800, None),
    ]
    client.post(
        "/api/import", content=amex_csv(amex, inject_canaries=False), headers=OCTET
    )
    r = client.post(
        "/api/import", content=rogers_csv(rog, inject_canaries=False), headers=OCTET
    )
    assert r.json()["added"] == 2
    ov = client.get("/api/overview", params={"month": "2026-07"}).json()
    assert ov["total_cents"] == sum(t.amount_cents for t in amex + rog)
    rows = client.get("/api/merchants", params={"month": "2026-07"}).json()
    assert (
        len(rows) == 10
    )  # top-10 merchants view; the total above proves all 12 rows are counted
