import subprocess
import sys
from contextlib import closing
from datetime import date
from pathlib import Path

import pytest
from factories import CANARIES, FakeTxn, amex_csv, pdf_file

import budget.cli
import budget.pipeline
from budget.analytics import to_frame
from budget.api import views
from budget.categorize.rules import load_user_rules
from budget.cli import main
from budget.models import Category
from budget.privacy.scrub import ScrubResult
from budget.store.db import connect, fetch_txns

TXNS = [
    FakeTxn(date(2026, 2, 1), "LOBLAWS", 10000, None),
    FakeTxn(date(2026, 3, 1), "LOBLAWS", 12000, None),
    FakeTxn(date(2026, 3, 2), "ZZQX THING", 1200, None),
    FakeTxn(date(2026, 3, 3), "ZZQX THING", 300, None),
    FakeTxn(date(2026, 3, 4), "QQWW OTHER", 500, None),
]


@pytest.fixture
def conf(tmp_path: Path) -> Path:
    p = tmp_path / "budget.toml"
    p.write_text(f'owner_names = ["{CANARIES["name"]}"]\n')
    return p


@pytest.fixture
def stmt(tmp_path: Path) -> Path:
    p = tmp_path / "s.csv"
    p.write_bytes(amex_csv(TXNS))
    return p


def run(conf: Path, *args: str) -> int:
    return main(["--config", str(conf), *args])


def test_import_success_output_exact(
    conf: Path, stmt: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(conf, "import", str(stmt)) == 0
    out = capsys.readouterr().out
    lines = out.splitlines()
    assert (
        lines[0] == "amex_ca: 6 added, 0 duplicates, 0 pending skipped, 3 uncategorized"
    )
    assert any(ln.startswith("  row ") and "[removed: " in ln for ln in lines)
    assert lines[-1] == "You can now delete the original statement file(s)."
    assert CANARIES["card"] not in out


def test_import_pdf_prints_only_scrubbed_rows(
    conf: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    p = tmp_path / "s.pdf"
    p.write_bytes(
        pdf_file(
            [
                [
                    f"Account {CANARIES['card']}",
                    f"Jan 5, 2026 SHOP {CANARIES['card']} 4.50",
                ]
            ]
        )
    )
    assert run(conf, "import", str(p)) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0].startswith("pdf: 1 added")
    assert "SHOP [CARD]" in out
    assert CANARIES["card"] not in out


def test_import_prints_overlap_warning(
    conf: Path, stmt: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run(conf, "import", str(stmt))
    capsys.readouterr()
    assert run(conf, "import", str(stmt)) == 0
    out = capsys.readouterr().out
    assert (
        "warning: amex_ca already has transactions in this date range "
        "(possible CSV+OFX double import)"
    ) in out
    assert "0 added, 6 duplicates" in out


def test_import_privacy_abort_exit_2_no_value_printed(
    conf: Path,
    stmt: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def identity(desc: str, names: object) -> ScrubResult:
        return ScrubResult(desc.upper(), frozenset())

    monkeypatch.setattr(budget.pipeline, "scrub", identity)
    other = stmt.with_name("t.csv")
    other.write_bytes(stmt.read_bytes())
    assert run(conf, "import", str(stmt), str(other)) == 2
    cap = capsys.readouterr()
    assert cap.err.startswith("privacy abort: PII detected in row ")
    assert "t.csv" not in cap.out + cap.err
    for v in CANARIES.values():
        assert v not in cap.out + cap.err
    assert "You can now delete" not in cap.out


def test_import_unknown_format_exit_1(
    conf: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = tmp_path / "bad.csv"
    bad.write_bytes(b"nothing,useful\n1,2\n")
    assert run(conf, "import", str(bad)) == 1
    assert capsys.readouterr().err.startswith("error: ")


def test_import_missing_config_exit_1(
    tmp_path: Path, stmt: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "nope.toml"
    assert run(missing, "import", str(stmt)) == 1
    assert capsys.readouterr().err == (
        f"error: config file not found: {missing} (set it with --config PATH)\n"
    )


def test_import_missing_file_exit_1(
    conf: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "gone.csv"
    assert run(conf, "import", str(missing)) == 1
    assert capsys.readouterr().err == f"error: cannot read {missing}\n"


def test_import_unexpected_exception_leaks_nothing(
    conf: Path,
    stmt: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def boom(*a: object, **k: object) -> None:
        raise RuntimeError(CANARIES["card"])

    monkeypatch.setattr(budget.cli, "import_bytes", boom)
    assert run(conf, "import", str(stmt)) == 1
    cap = capsys.readouterr()
    assert cap.err == "error: unexpected failure\n"
    assert cap.out == ""


def _seed(conf: Path, stmt: Path) -> None:
    run(conf, "import", str(stmt))


def test_review_assigns_and_persists_rule(
    conf: Path,
    stmt: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _seed(conf, stmt)
    capsys.readouterr()
    answers = iter(["1", "q"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    assert run(conf, "review") == 0
    out = capsys.readouterr().out
    assert "ZZQX THING (2x)" in out
    assert "  1. Groceries" in out
    assert "Uncategorized" not in out.split("\n", 1)[1]
    assert "ZZQX THING -> Groceries (2 updated)" in out
    root = conf.parent
    assert load_user_rules(root / "data/rules.json")["ZZQX THING"] == Category.GROCERIES
    with closing(connect(root / "data/budget.db")) as conn:
        assert sum(t.category == Category.GROCERIES for t in fetch_txns(conn)) == 4


def test_review_skip_and_quit(
    conf: Path,
    stmt: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _seed(conf, stmt)
    capsys.readouterr()
    answers = iter(["s", "s", "s"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    assert run(conf, "review") == 0
    assert "->" not in capsys.readouterr().out


def test_review_invalid_input_reprompts_and_eof_quits(
    conf: Path,
    stmt: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _seed(conf, stmt)
    capsys.readouterr()
    answers = iter(["zzz", "0", "99"])

    def fake(prompt: str = "") -> str:
        try:
            return next(answers)
        except StopIteration:
            raise EOFError from None

    monkeypatch.setattr("builtins.input", fake)
    assert run(conf, "review") == 0
    out = capsys.readouterr().out
    assert out.count("ZZQX THING (2x)") == 1
    assert "->" not in out


def test_review_nothing(conf: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(conf, "review") == 0
    assert capsys.readouterr().out == "Nothing to review.\n"


def test_summary_default_latest_month(
    conf: Path, stmt: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _seed(conf, stmt)
    capsys.readouterr()
    assert run(conf, "summary") == 0
    out = capsys.readouterr().out
    assert out.startswith("Spending for 2026-03\n")
    assert f"  {'Groceries':<14}$120.00\n" in out
    assert f"  {'Uncategorized':<14}$20.00\n" in out
    assert f"  {'Total':<14}$140.00\n" in out


def test_summary_explicit_month(
    conf: Path, stmt: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _seed(conf, stmt)
    capsys.readouterr()
    assert run(conf, "summary", "--month", "2026-02") == 0
    out = capsys.readouterr().out
    assert out.startswith("Spending for 2026-02\n")
    assert f"  {'Total':<14}$100.00" in out
    assert "Uncategorized" not in out


def test_summary_prints_insights(
    conf: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = [FakeTxn(date(2026, m, 5), "NETFLIX", 1500, None) for m in (1, 2, 3)]
    p = tmp_path / "r.csv"
    p.write_bytes(amex_csv(rows))
    run(conf, "import", str(p))
    capsys.readouterr()
    assert run(conf, "summary") == 0
    out = capsys.readouterr().out
    assert "\n\nYou have 1 recurring charges" in out


def test_summary_empty_db(conf: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(conf, "summary") == 0
    assert capsys.readouterr().out == "No transactions yet. Run: budget import FILE\n"


@pytest.mark.parametrize("month", ["2026-13", "2026-1", "x", "2026-00"])
def test_summary_bad_month_format_exit_1(
    conf: Path, month: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(conf, "summary", "--month", month) == 1
    assert capsys.readouterr().err == "error: month must be YYYY-MM\n"


def test_no_args_prints_help_exit_1(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 1
    cap = capsys.readouterr()
    assert "usage:" in cap.err
    assert cap.out == ""


def test_import_no_files_exit_1(conf: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(conf, "import") == 1
    assert "usage:" in capsys.readouterr().err


def test_review_keyboard_interrupt_exit_130(
    conf: Path,
    stmt: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _seed(conf, stmt)
    capsys.readouterr()

    def ctrl_c(prompt: str = "") -> str:
        raise KeyboardInterrupt

    monkeypatch.setattr("builtins.input", ctrl_c)
    assert run(conf, "review") == 130
    assert capsys.readouterr().err == "interrupted\n"


def test_summary_trailing_newline_month_rejected(
    conf: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(conf, "summary", "--month", "2026-03\n") == 1
    assert capsys.readouterr().err == "error: month must be YYYY-MM\n"


def test_summary_month_without_data(
    conf: Path, stmt: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _seed(conf, stmt)
    capsys.readouterr()
    assert run(conf, "summary", "--month", "2030-01") == 0
    assert capsys.readouterr().out == f"Spending for 2030-01\n  {'Total':<14}$0.00\n"


@pytest.fixture
def dist(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    d = tmp_path / "dist"
    d.mkdir()
    monkeypatch.setattr(budget.cli, "STATIC_DIR", d)
    return d


def test_dashboard_missing_build_exit_1(
    conf: Path, dist: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(conf, "dashboard") == 1
    assert capsys.readouterr().err == "error: web app not built. Run: make web-build\n"


def test_static_dir_default_is_repo_web_dist() -> None:
    expected = Path(__file__).resolve().parents[1] / "web" / "dist"
    assert expected == budget.cli.STATIC_DIR


def _fake_serve(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[list[tuple[object, ...]], list[str]]:
    served: list[tuple[object, ...]] = []
    opened: list[str] = []
    monkeypatch.setattr(
        "budget.api.serve", lambda cfg, d, dev: served.append((cfg, d, dev))
    )
    monkeypatch.setattr(budget.cli.webbrowser, "open", opened.append)
    return served, opened


def test_dashboard_calls_serve_and_opens_browser(
    conf: Path,
    dist: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (dist / "index.html").write_text("x")
    served, opened = _fake_serve(monkeypatch)
    assert run(conf, "dashboard") == 0
    assert capsys.readouterr().out == "Budget running at http://127.0.0.1:8765\n"
    assert opened == ["http://127.0.0.1:8765"]
    [(cfg, d, dev)] = served
    assert (d, dev) == (dist, False)
    assert cfg == budget.cli.load_config(conf)


def test_dashboard_dev_flag_enables_dev_cors(
    conf: Path, dist: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (dist / "index.html").write_text("x")
    served, _ = _fake_serve(monkeypatch)
    assert run(conf, "dashboard", "--dev") == 0
    assert served[0][2] is True


def test_dashboard_missing_config_exit_1(
    tmp_path: Path, dist: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (dist / "index.html").write_text("x")
    missing = tmp_path / "nope.toml"
    assert run(missing, "dashboard") == 1
    assert "config file not found: " in capsys.readouterr().err


def test_cli_import_does_not_load_fastapi() -> None:
    code = (
        "import sys, budget.cli; "
        "print('fastapi' in sys.modules, 'uvicorn' in sys.modules)"
    )
    out = subprocess.run(  # noqa: S603 - fixed argv, no untrusted input
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    ).stdout
    assert out == "False False\n"


def test_usage_error_names_prog_on_stderr(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--bogus"]) == 1
    cap = capsys.readouterr()
    assert "budget: error: unrecognized arguments: --bogus" in cap.err.splitlines()
    assert cap.err.startswith("usage: budget ")
    assert cap.out == ""


def test_import_lists_every_removed_kind_sorted(
    conf: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    desc = f"SHOP {CANARIES['name']} {CANARIES['card']}"
    p = tmp_path / "two.csv"
    p.write_bytes(amex_csv([FakeTxn(date(2026, 3, 1), desc, 100, None)]))
    assert run(conf, "import", str(p)) == 0
    assert "[removed: card, person]" in capsys.readouterr().out


def test_review_prompt_and_last_category(
    conf: Path,
    stmt: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _seed(conf, stmt)
    capsys.readouterr()
    prompts: list[str] = []
    answers = iter([str(len(Category) - 1), "q"])

    def fake(prompt: str = "") -> str:
        prompts.append(prompt)
        return next(answers)

    monkeypatch.setattr("builtins.input", fake)
    assert run(conf, "review") == 0
    assert prompts == ["> ", "> "]
    assert "ZZQX THING -> Card payment (2 updated)" in capsys.readouterr().out


def test_summary_shows_one_cent_category(
    conf: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    p = tmp_path / "cent.csv"
    p.write_bytes(amex_csv([FakeTxn(date(2026, 3, 1), "LOBLAWS", 1, None)]))
    run(conf, "import", str(p))
    capsys.readouterr()
    assert run(conf, "summary") == 0
    assert "  Groceries     $0.01" in capsys.readouterr().out


def test_summary_total_matches_api_when_refund_exceeds_charge(
    conf: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = [
        FakeTxn(date(2026, 3, 1), "STARBUCKS", 1000, None),
        FakeTxn(date(2026, 3, 2), "LOBLAWS", -3000, None),
    ]
    p = tmp_path / "refund.csv"
    p.write_bytes(amex_csv(rows, inject_canaries=False))
    run(conf, "import", str(p))
    capsys.readouterr()
    assert run(conf, "summary") == 0
    out = capsys.readouterr().out
    assert f"  {'Total':<14}-$20.00\n" in out
    with closing(connect(conf.parent / "data/budget.db")) as conn:
        df = to_frame(fetch_txns(conn))
    assert views.overview(df, "2026-03")["total_cents"] == -2000


def test_config_defaults_to_budget_toml_in_cwd(
    conf: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(conf.parent)
    assert main(["summary"]) == 0
    assert capsys.readouterr().out == "No transactions yet. Run: budget import FILE\n"


def test_subcommands_have_help(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        main(["--help"])
    out = capsys.readouterr().out
    for cmd, text in [
        ("import", "Import statement files"),
        ("review", "Categorize uncategorized merchants"),
        ("summary", "Show a month's spending"),
        ("dashboard", "Open the local web dashboard"),
    ]:
        assert f"{cmd}" in out
        assert text in out


def test_recategorize_reports_count(
    conf: Path, stmt: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _seed(conf, stmt)
    root = conf.parent
    with closing(connect(root / "data/budget.db")) as conn:
        conn.execute("UPDATE txns SET category='Uncategorized'")
        conn.commit()
    capsys.readouterr()
    assert run(conf, "recategorize") == 0
    assert capsys.readouterr().out == "3 recategorized, 3 still uncategorized\n"


def test_pdfcheck_prints_counts_only(
    conf: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    p = tmp_path / "s.pdf"
    p.write_bytes(pdf_file([["Jan 5 Jan 6 COFFEE SHOP 4.50", "Jan 1, 2026"]]))
    assert run(conf, "pdfcheck", str(p)) == 0
    out = capsys.readouterr().out
    assert "rows parsed: 1" in out
    assert "COFFEE" not in out
