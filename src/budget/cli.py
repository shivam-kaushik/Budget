"""`budget` CLI. Errors print only str(e): frames can hold statement rows (P5)."""

import argparse
import re
import sqlite3
import sys
import webbrowser
from collections.abc import Callable
from contextlib import closing
from pathlib import Path
from typing import NoReturn

from budget.analytics import compare_to_baseline, month_total_cents, to_frame
from budget.categorize.rules import load_user_rules, save_user_rule
from budget.config import Config, ConfigError, load_config
from budget.insights import build_insights
from budget.models import Category
from budget.money import fmt_cents
from budget.parsers.errors import ParseError, UnknownFormatError
from budget.parsers.pdf_parser import diagnose_pdf
from budget.pipeline import import_bytes
from budget.privacy.guard import PiiLeakError
from budget.store.db import (
    connect,
    fetch_txns,
    recategorize_uncategorized,
    set_category,
    uncategorized_merchants,
)

_MONTH = re.compile(r"\d{4}-(0[1-9]|1[0-2])")
_CATS = [c for c in Category if c is not Category.UNCATEGORIZED]
STATIC_DIR = Path(__file__).resolve().parents[2] / "web" / "dist"  # repo root


class _UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # Exit 2 is reserved for privacy aborts.
        self.print_usage(sys.stderr)
        print(f"{self.prog}: error: {message}", file=sys.stderr)
        raise _UsageError


class _UserError(Exception):
    """Message is safe to print; exit code 1."""


def _import(cfg: Config, args: argparse.Namespace) -> int:
    with closing(connect(cfg.db_path)) as conn:
        return _import_all(cfg, conn, args)


def _import_all(cfg: Config, conn: sqlite3.Connection, args: argparse.Namespace) -> int:
    for name in args.files:
        try:
            data = Path(name).read_bytes()
        except OSError:
            raise _UserError(f"cannot read {name}") from None
        r = import_bytes(data, conn, cfg)
        print(
            f"{r.source}: {r.added} added, {r.skipped_duplicates} duplicates, "
            f"{r.skipped_pending} pending skipped, {r.uncategorized} uncategorized"
        )
        if r.overlap:
            print(
                f"warning: {r.source} already has transactions in this date range "
                "(possible CSV+OFX double import)"
            )
        for c in r.changes:
            kinds = ", ".join(sorted(c.removed))
            print(f"  row {c.row_number}: {c.cleaned}  [removed: {kinds}]")
    print("You can now delete the original statement file(s).")
    return 0


def _ask() -> str:
    try:
        return input("> ").strip().lower()
    except EOFError:
        return "q"


def _review(cfg: Config, args: argparse.Namespace) -> int:
    with closing(connect(cfg.db_path)) as conn:
        return _review_all(cfg, conn)


def _review_all(cfg: Config, conn: sqlite3.Connection) -> int:
    queue = uncategorized_merchants(conn)
    if not queue:
        print("Nothing to review.")
        return 0
    for merchant, count in queue:
        print(f"{merchant} ({count}x)")
        for i, cat in enumerate(_CATS, 1):
            print(f"  {i}. {cat.value}")
        while True:
            ans = _ask()
            if ans == "q":
                return 0
            if ans == "s":
                break
            if ans.isdecimal() and 1 <= int(ans) <= len(_CATS):
                cat = _CATS[int(ans) - 1]
                n = set_category(conn, merchant, cat)
                save_user_rule(cfg.rules_path, merchant, cat)
                print(f"{merchant} -> {cat.value} ({n} updated)")
                break
    return 0


def _recategorize(cfg: Config, args: argparse.Namespace) -> int:
    with closing(connect(cfg.db_path)) as conn:
        n = recategorize_uncategorized(conn, load_user_rules(cfg.rules_path))
        left = sum(n for _, n in uncategorized_merchants(conn))
    print(f"{n} recategorized, {left} still uncategorized")
    return 0


def _pdfcheck(cfg: Config, args: argparse.Namespace) -> int:
    print(diagnose_pdf(Path(args.file).read_bytes()))
    return 0


def _summary(cfg: Config, args: argparse.Namespace) -> int:
    if args.month is not None and not _MONTH.fullmatch(args.month):
        raise _UserError("month must be YYYY-MM")
    with closing(connect(cfg.db_path)) as conn:
        txns = fetch_txns(conn)
    if not txns:
        print("No transactions yet. Run: budget import FILE")
        return 0
    df = to_frame(txns)
    month = args.month or str(df["month"].max())
    print(f"Spending for {month}")
    cmp = compare_to_baseline(df, month)
    cmp = cmp[cmp["current_cents"] > 0]
    for cat, cents in zip(cmp["category"], cmp["current_cents"], strict=True):
        print(f"  {cat:<14}{fmt_cents(int(cents))}")
    print(f"  {'Total':<14}{fmt_cents(month_total_cents(df, month))}")
    insights = build_insights(df, month)
    if insights:
        print()
        for i in insights:
            print(i.text)
    return 0


def _dashboard(cfg: Config, args: argparse.Namespace) -> int:
    if not (STATIC_DIR / "index.html").is_file():
        raise _UserError("web app not built. Run: make web-build")
    import budget.api  # lazy: other commands must not load fastapi/uvicorn

    url = f"http://{budget.api.HOST}:{budget.api.PORT}"
    print(f"Budget running at {url}", flush=True)
    webbrowser.open(url)
    budget.api.serve(cfg, STATIC_DIR, dev=args.dev)
    return 0


def _parser() -> _Parser:
    p = _Parser(prog="budget")
    p.add_argument("--config", type=Path, default=Path("budget.toml"))
    sub = p.add_subparsers(dest="cmd")
    imp = sub.add_parser("import", help="Import statement files (CSV/OFX/PDF)")
    imp.add_argument("files", nargs="+")
    sub.add_parser("recategorize", help="Re-apply built-in rules to uncategorized rows")
    sub.add_parser(
        "pdfcheck", help="Count what a PDF yields (no statement text)"
    ).add_argument("file")
    sub.add_parser("review", help="Categorize uncategorized merchants")
    sub.add_parser("summary", help="Show a month's spending").add_argument("--month")
    dash = sub.add_parser("dashboard", help="Open the local web dashboard")
    dash.add_argument("--dev", action="store_true")
    return p


_COMMANDS: dict[str, Callable[[Config, argparse.Namespace], int]] = {
    "import": _import,
    "recategorize": _recategorize,
    "pdfcheck": _pdfcheck,
    "review": _review,
    "summary": _summary,
    "dashboard": _dashboard,
}


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    try:
        args = parser.parse_args(argv)
    except _UsageError:
        return 1
    if args.cmd is None:
        parser.print_help(sys.stderr)
        return 1
    try:
        return _COMMANDS[args.cmd](load_config(args.config), args)
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130
    except PiiLeakError as e:
        print(f"privacy abort: {e}", file=sys.stderr)
        return 2
    except (_UserError, ParseError, UnknownFormatError, ConfigError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except Exception:  # never surface details: frames hold statement rows
        print("error: unexpected failure", file=sys.stderr)
        return 1
