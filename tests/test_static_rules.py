"""Static privacy rules over the source tree, config files and the web bundle."""

import ast
import json
import re
import tomllib
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
DIST = ROOT / "web" / "dist"

FORBIDDEN = {"socket", "urllib", "http", "requests", "httpx", "aiohttp"}
FORBIDDEN |= {"subprocess", "ftplib", "smtplib", "telnetlib"}
API_ONLY = {"fastapi", "uvicorn", "starlette", "pydantic"}
CLI_ONLY = {"webbrowser"}
RAW_NAMES = {"description", "data"}
LOGGERS = {"logging", "logger", "log"}
DYNAMIC = "<dynamic import>"

# Remote URLs that are inert strings inside vendor JS (error-message text and
# r3f's inlined package.json); the bundle never fetches them and CSP is 'self'.
VENDOR_URLS = (
    "https://react.dev/errors/",
    "https://github.com/pmndrs/react-three-fiber",
    "https://github.com/pmndrs/react-three-fiber.git",
    "https://opencollective.com/react-three-fiber",
    "https://docs.pmnd.rs/react-three-fiber/api/objects",
    "https://github.com/react-spring/react-use-measure/#resize-observer-polyfills",
    "https://github.com/drcmda",
    "https://github.com/joshuaellis",
    "https://github.com/codyjasonbennett",
    "https://github.com/krispya",
)
LOCAL_URLS = ("http://127.0.0.1", "http://localhost", "http://www.w3.org/")
URL = re.compile(r"https?://[^\s\"'`<>()\\]*")
ANALYTICS = re.compile(
    r"^(@sentry/|posthog|@vercel/analytics$|mixpanel|@google-analytics/)"
)


def _is_dynamic_import(func: ast.expr) -> bool:
    if isinstance(func, ast.Name):
        return func.id in {"__import__", "import_module"}
    return isinstance(func, ast.Attribute) and func.attr == "import_module"


def _modules(tree: ast.AST) -> list[str]:
    """Imported module names; a dynamic import of a non-constant is DYNAMIC."""
    out: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            out.append(node.module)
        elif isinstance(node, ast.Call) and _is_dynamic_import(node.func):
            arg = node.args[0] if node.args else None
            ok = isinstance(arg, ast.Constant) and isinstance(arg.value, str)
            out.append(arg.value if ok and isinstance(arg, ast.Constant) else DYNAMIC)
    return out


def network_import_violations(src: Path) -> list[str]:
    bad: list[str] = []
    for path in sorted(src.rglob("*.py")):
        rel = path.relative_to(src).as_posix()
        for mod in _modules(ast.parse(path.read_text(encoding="utf-8"))):
            top = mod.split(".")[0]
            if (
                mod == DYNAMIC
                or top in FORBIDDEN
                or (top in API_ONLY and not rel.startswith("budget/api/"))
                or (top in CLI_ONLY and rel != "budget/cli.py")
            ):
                bad.append(f"{rel}: {mod}")
    return bad


def _is_output_call(func: ast.expr) -> bool:
    if isinstance(func, ast.Name):
        return func.id == "print"
    return (
        isinstance(func, ast.Attribute)
        and isinstance(func.value, ast.Name)
        and func.value.id in LOGGERS
    )


def raw_print_violations(src: Path) -> list[str]:
    bad: list[str] = []
    for path in sorted(src.rglob("*.py")):
        rel = path.relative_to(src).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for call in ast.walk(tree):
            if not isinstance(call, ast.Call) or not _is_output_call(call.func):
                continue
            args = [*call.args, *(k.value for k in call.keywords)]
            for node in (n for a in args for n in ast.walk(a)):
                raw = (isinstance(node, ast.Name) and node.id in RAW_NAMES) or (
                    isinstance(node, ast.Attribute)
                    and (
                        node.attr == "description"
                        # Scrubbed text is printed only by `budget import` (cli.py).
                        or (node.attr == "cleaned" and rel != "budget/cli.py")
                    )
                )
                if raw:
                    bad.append(f"{rel}:{call.lineno}")
    return bad


def remote_urls(dist: Path) -> list[str]:
    bad: list[str] = []
    for path in sorted(p for p in dist.rglob("*") if p.is_file()):
        text = path.read_bytes().decode("utf-8", errors="replace")
        allowed = LOCAL_URLS + (VENDOR_URLS if path.suffix == ".js" else ())
        rel = path.relative_to(dist).as_posix()
        bad += [f"{rel}: {u}" for u in URL.findall(text) if not _allowed(u, allowed)]
    return bad


def _allowed(url: str, prefixes: tuple[str, ...]) -> bool:
    # The prefix must end at a URL boundary: "http://127.0.0.1.evil" is remote.
    return any(
        url.startswith(p)
        and (p.endswith("/") or url[len(p) : len(p) + 1] in ("", ":", "/", "?", "#"))
        for p in prefixes
    )


def analytics_deps(pkg: dict[str, Any]) -> list[str]:
    names = [*pkg.get("dependencies", {}), *pkg.get("devDependencies", {})]
    return [n for n in names if ANALYTICS.match(n)]


def _tree(tmp_path: Path, files: dict[str, str]) -> Path:
    for rel, body in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(body, encoding="utf-8")
    return tmp_path


def test_no_network_imports_in_src() -> None:
    assert network_import_violations(SRC) == []


@pytest.mark.parametrize(
    ("rel", "body"),
    [
        ("budget/x.py", "import socket\n"),
        ("budget/x.py", "import urllib.request\n"),
        ("budget/x.py", "from http import client\n"),
        ("budget/x.py", "def f():\n    import requests\n"),
        ("budget/x.py", "import httpx as h\n"),
        ("budget/x.py", "from aiohttp import web\n"),
        ("budget/x.py", "import subprocess\n"),
        ("budget/x.py", "import ftplib\n"),
        ("budget/x.py", "import smtplib\n"),
        ("budget/x.py", "import telnetlib\n"),
        ("budget/api/x.py", "import socket\n"),
        ("budget/x.py", "from fastapi import FastAPI\n"),
        ("budget/x.py", "import uvicorn\n"),
        ("budget/x.py", "from starlette.types import Scope\n"),
        ("budget/x.py", "from pydantic import BaseModel\n"),
        ("budget/cli.py", "import uvicorn\n"),
        ("budget/x.py", "import webbrowser\n"),
        ("budget/api/x.py", "import webbrowser\n"),
        ("budget/x.py", "__import__('socket')\n"),
        ("budget/x.py", "import importlib\nimportlib.import_module('http.client')\n"),
        (
            "budget/x.py",
            "from importlib import import_module\nimport_module('requests')\n",
        ),
        ("budget/x.py", "import_module('fastapi')\n"),
        ("budget/cli.py", "__import__('uvicorn')\n"),
        ("budget/x.py", "__import__(name)\n"),
        ("budget/x.py", "importlib.import_module(f'{x}')\n"),
        ("budget/api/x.py", "import_module()\n"),
    ],
)
def test_network_checker_catches_violation(tmp_path: Path, rel: str, body: str) -> None:
    assert network_import_violations(_tree(tmp_path, {rel: body})) != []


def test_network_checker_allows_scoped_imports(tmp_path: Path) -> None:
    src = _tree(
        tmp_path,
        {
            "budget/api/a.py": "import uvicorn\nfrom fastapi import FastAPI\n",
            "budget/api/b.py": "from starlette.types import Scope\nimport pydantic\n",
            "budget/cli.py": "import webbrowser\n",
            "budget/c.py": "from . import sockets\nimport socketserverx\nimport os\n",
            "budget/d.py": "import importlib\nimportlib.import_module('json')\n"
            "from importlib.resources import files\nfiles('budget')\n",
            "budget/api/e.py": "__import__('starlette.types')\n",
        },
    )
    assert network_import_violations(src) == []


def test_no_print_of_raw_description() -> None:
    assert raw_print_violations(SRC) == []


@pytest.mark.parametrize(
    ("rel", "body"),
    [
        ("budget/x.py", "print(description)\n"),
        ("budget/x.py", "print(f'{data!r}')\n"),
        ("budget/x.py", "print('x', file=data)\n"),
        ("budget/x.py", "print(row.description)\n"),
        ("budget/x.py", "logging.warning('%s', description)\n"),
        ("budget/x.py", "logger.info(data)\n"),
        ("budget/x.py", "log.error(t.description)\n"),
        ("budget/cli.py", "print(r.description)\n"),
        ("budget/x.py", "print(c.cleaned)\n"),
    ],
)
def test_print_checker_catches_violation(tmp_path: Path, rel: str, body: str) -> None:
    assert raw_print_violations(_tree(tmp_path, {rel: body})) != []


def test_print_checker_allows_safe_calls(tmp_path: Path) -> None:
    src = _tree(
        tmp_path,
        {
            "budget/cli.py": "print(f'row {c.row_number}: {c.cleaned}')\n",
            "budget/x.py": "print(n)\nlog.setLevel(1)\nfoo(description)\n",
        },
    )
    assert raw_print_violations(src) == []


def test_gitignore_entries() -> None:
    lines = set((ROOT / ".gitignore").read_text(encoding="utf-8").splitlines())
    required = {"/data/", "/statements/", "budget.toml", "*.ofx", "*.qfx", "/*.csv"}
    required |= {"web/node_modules/", "web/dist/", "web/coverage/"}
    required |= {"web/test-results/", "web/playwright-report/", "web/.vitest/"}
    assert required - lines == set()


def test_example_config_has_placeholder_name_only() -> None:
    cfg = tomllib.loads((ROOT / "budget.example.toml").read_text(encoding="utf-8"))
    assert cfg["owner_names"] == ["YOUR NAME"]
    assert cfg["deny_terms"] == []


@pytest.mark.skipif(not DIST.is_dir(), reason="web/dist missing: run make web-build")
def test_web_dist_has_no_remote_urls() -> None:
    assert remote_urls(DIST) == []


def test_url_checker_catches_remote_urls(tmp_path: Path) -> None:
    dist = _tree(
        tmp_path,
        {
            "index.html": '<link href="https://fonts.googleapis.com/x">'
            '<a href="https://react.dev/errors/1">',
            "assets/a.js": "fetch(`https://evil.example/t`);u='http://127.0.0.1.evil'"
            ";v='http://localhost.evil.example/x';w='https://github.com/drcmda.evil'",
            "assets/b.css": "@import url(http://cdn.example/x.css);",
        },
    )
    (dist / "assets" / "f.woff2").write_bytes(b"\xff\xfehttps://bin.example/")
    assert remote_urls(dist) == [
        "assets/a.js: https://evil.example/t",
        "assets/a.js: http://127.0.0.1.evil",
        "assets/a.js: http://localhost.evil.example/x",
        "assets/a.js: https://github.com/drcmda.evil",
        "assets/b.css: http://cdn.example/x.css",
        "assets/f.woff2: https://bin.example/",
        "index.html: https://fonts.googleapis.com/x",
        "index.html: https://react.dev/errors/1",
    ]


def test_url_checker_allows_local_and_namespace_urls(tmp_path: Path) -> None:
    dist = _tree(
        tmp_path,
        {
            "index.html": '<svg xmlns="http://www.w3.org/2000/svg">',
            "assets/a.js": "'http://127.0.0.1:8765/api';'http://localhost:5173';"
            "'http://localhost';'https://react.dev/errors/'+e;"
            "'https://github.com/pmndrs/react-three-fiber#readme'",
        },
    )
    assert remote_urls(dist) == []


def test_web_package_has_no_analytics_deps() -> None:
    pkg = json.loads((ROOT / "web" / "package.json").read_text(encoding="utf-8"))
    assert analytics_deps(pkg) == []


def test_analytics_checker_catches_sdks() -> None:
    pkg = {
        "dependencies": {"@sentry/react": "1", "posthog-js": "1", "react": "1"},
        "devDependencies": {
            "@vercel/analytics": "1",
            "mixpanel-browser": "1",
            "@google-analytics/data": "1",
            "@vercel/og": "1",
        },
    }
    assert analytics_deps(pkg) == [
        "@sentry/react",
        "posthog-js",
        "@vercel/analytics",
        "mixpanel-browser",
        "@google-analytics/data",
    ]
