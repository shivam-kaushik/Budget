from pathlib import Path
from typing import Any

import pytest
from factories import api_client
from fastapi.testclient import TestClient

import budget.api
from budget.api import HOST, PORT, serve, views
from budget.config import Config

HEADERS = {
    "content-security-policy": (
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "frame-ancestors 'none'"
    ),
    "x-content-type-options": "nosniff",
    "referrer-policy": "no-referrer",
}
OK_BODY = {"merchant": "ZZQX THING", "category": "Groceries"}


@pytest.fixture
def client(seeded_cfg: Config) -> TestClient:
    return api_client(seeded_cfg)


def test_rejects_foreign_host_header(client: TestClient) -> None:
    r = client.get("/api/months", headers={"Host": "evil.com"})
    assert r.status_code == 400
    assert r.headers["x-content-type-options"] == "nosniff"


def test_accepts_localhost_host_header(client: TestClient) -> None:
    r = client.get("/api/months", headers={"Host": "localhost:8765"})
    assert r.status_code == 200


@pytest.mark.parametrize(
    "origin", ["http://evil.com", "http://localhost:5173", "null", "http://127.0.0.1"]
)
def test_post_rejects_foreign_origin_403(client: TestClient, origin: str) -> None:
    r = client.post("/api/review", json=OK_BODY, headers={"Origin": origin})
    assert r.status_code == 403
    assert client.get("/api/review").json() != []


@pytest.mark.parametrize(
    "ctype",
    ["application/x-www-form-urlencoded", "multipart/form-data", "text/plain", None],
)
def test_post_rejects_form_content_type_403(
    client: TestClient, ctype: str | None
) -> None:
    headers = {"Content-Type": ctype} if ctype else {}
    r = client.post(
        "/api/review",
        content=b'{"merchant": "ZZQX THING", "category": "Groceries"}',
        headers=headers,
    )
    assert r.status_code == 403
    assert client.get("/api/review").json() != []


@pytest.mark.parametrize(
    "origin", [None, "http://127.0.0.1:8765", "http://localhost:8765"]
)
def test_post_allows_no_origin(client: TestClient, origin: str | None) -> None:
    headers = {"Origin": origin} if origin else {}
    r = client.post("/api/review", json=OK_BODY, headers=headers)
    assert r.status_code == 200


def test_post_allows_charset_suffix(client: TestClient) -> None:
    r = client.post(
        "/api/review",
        content=b'{"merchant": "ZZQX THING", "category": "Groceries"}',
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    assert r.status_code == 200


@pytest.mark.parametrize(
    ("method", "path", "status"),
    [
        ("GET", "/api/categories", 200),
        ("GET", "/api/months", 200),
        ("GET", "/api/overview?month=2026-08", 200),
        ("GET", "/api/overview?month=bad", 422),
        ("GET", "/api/trends", 200),
        ("GET", "/api/merchants?month=2026-08", 200),
        ("GET", "/api/subscriptions", 200),
        ("GET", "/api/review", 200),
        ("GET", "/api/nope", 404),
        ("POST", "/api/review", 403),
        ("GET", "/assets/app.js", 200),
        ("GET", "/deep/link", 200),
    ],
)
def test_security_headers_on_every_response(
    seeded_cfg: Config, tmp_path: Path, method: str, path: str, status: int
) -> None:
    (tmp_path / "dist" / "assets").mkdir(parents=True)
    (tmp_path / "dist" / "index.html").write_text("x")
    (tmp_path / "dist" / "assets" / "app.js").write_text("x")
    r = api_client(seeded_cfg, tmp_path / "dist").request(method, path)
    assert r.status_code == status
    for k, v in HEADERS.items():
        assert r.headers[k] == v


def test_security_headers_on_500(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*a: object) -> None:
        raise RuntimeError("x")

    monkeypatch.setattr(views, "months", boom)
    r = client.get("/api/months")
    assert r.status_code == 500
    for k, v in HEADERS.items():
        assert r.headers[k] == v


def test_no_docs_routes(client: TestClient) -> None:
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404


def test_no_cors_headers_without_dev(client: TestClient) -> None:
    r = client.get("/api/months", headers={"Origin": "http://localhost:5173"})
    assert "access-control-allow-origin" not in r.headers
    pre = client.options(
        "/api/review",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert "access-control-allow-origin" not in pre.headers


def test_dev_cors_only_vite_origin(seeded_cfg: Config) -> None:
    c = api_client(seeded_cfg, dev=True)
    r = c.get("/api/months", headers={"Origin": "http://localhost:5173"})
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
    r = c.get("/api/months", headers={"Origin": "http://evil.com"})
    assert "access-control-allow-origin" not in r.headers
    r = c.post("/api/review", json=OK_BODY, headers={"Origin": "http://localhost:5173"})
    assert r.status_code == 200
    r = c.post("/api/review", json=OK_BODY, headers={"Origin": "http://evil.com"})
    assert r.status_code == 403


def test_host_constant_is_loopback() -> None:
    assert (HOST, PORT) == ("127.0.0.1", 8765)


def test_serve_passes_loopback_host(
    api_cfg: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[Any, dict[str, Any]]] = []
    monkeypatch.setattr(
        budget.api.uvicorn, "run", lambda app, **kw: calls.append((app, kw))
    )
    serve(api_cfg, tmp_path, dev=False)
    [(app, kw)] = calls
    assert kw == {
        "host": "127.0.0.1",
        "port": 8765,
        "log_level": "warning",
        "access_log": False,
    }
    assert app.debug is False


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_dev_cors_preflight_allows_methods_and_json(
    seeded_cfg: Config, method: str
) -> None:
    pre = api_client(seeded_cfg, dev=True).options(
        "/api/review",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert pre.status_code == 200
    assert pre.headers["access-control-allow-origin"] == "http://localhost:5173"
    allowed = pre.headers["access-control-allow-headers"].lower().split(", ")
    assert "content-type" in allowed


def test_create_app_defaults_to_no_dev_origin(seeded_cfg: Config) -> None:
    from fastapi.testclient import TestClient

    c = TestClient(budget.api.create_app(seeded_cfg, None), base_url="http://127.0.0.1")
    r = c.post("/api/review", json=OK_BODY, headers={"Origin": "http://localhost:5173"})
    assert r.status_code == 403


@pytest.mark.parametrize("dev", [None, True])
def test_serve_builds_app_from_args(
    seeded_cfg: Config,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    dev: bool | None,
) -> None:
    from fastapi.testclient import TestClient

    apps: list[Any] = []
    monkeypatch.setattr(budget.api.uvicorn, "run", lambda app, **kw: apps.append(app))
    (tmp_path / "index.html").write_text("<p>spa</p>", encoding="utf-8")
    if dev is None:
        serve(seeded_cfg, tmp_path)
    else:
        serve(seeded_cfg, tmp_path, dev=dev)
    [app] = apps
    assert app.state.cfg is seeded_cfg
    c = TestClient(app, base_url="http://127.0.0.1:8765")
    assert c.get("/").text == "<p>spa</p>"
    r = c.post("/api/review", json=OK_BODY, headers={"Origin": "http://localhost:5173"})
    assert r.status_code == (200 if dev else 403)
