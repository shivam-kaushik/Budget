"""Seeds a synthetic DB in a temp dir and serves web/dist for Playwright (test-only).

Run from web/: `uv run python e2e/seed.py`. Uses the contract tests' fixed seed, so the
numbers match web/src/api/__fixtures__. No real names: owner_names is a placeholder.
"""

import sys
import tempfile
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))

from factories import API_SEED  # noqa: E402

from budget.api import serve  # noqa: E402
from budget.config import Config  # noqa: E402
from budget.store.db import connect, insert_txns  # noqa: E402


def main() -> None:
    dist = ROOT / "web" / "dist"
    if not (dist / "index.html").is_file():
        sys.exit("e2e: web/dist is missing. Run `make web-build` first.")
    with tempfile.TemporaryDirectory() as tmp:
        data = Path(tmp) / "data"
        cfg = Config(
            ("PLACEHOLDER OWNER",), (), data / "budget.db", data / "rules.json"
        )
        with closing(connect(cfg.db_path)) as conn:
            insert_txns(conn, API_SEED)
        serve(cfg, dist)


if __name__ == "__main__":
    main()
