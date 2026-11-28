"""Acceptance: no canary from a statement survives anywhere after import."""

import logging
import re
import tempfile
from datetime import date
from pathlib import Path

import pytest
from factories import CANARIES, FakeTxn, amex_csv, fake_txns, ofx_file, rogers_csv
from hypothesis import HealthCheck, given, settings

from budget.config import Config
from budget.pipeline import ImportReport, import_bytes
from budget.store.db import connect, fetch_txns

_DIGITS = [re.sub(r"\D", "", CANARIES[k]) for k in ("card", "phone", "ref")]
_WORDS = [w for k in ("name", "address") for w in CANARIES[k].split() if len(w) >= 4]
FORMS = sorted(
    {v.upper() for v in CANARIES.values()}
    | set(_DIGITS)
    | {CANARIES["postal"].replace(" ", "")}
    | set(_WORDS)
)
TXNS = [
    FakeTxn(date(2026, 3, 1), "COFFEE", 450, "Restaurants"),
    FakeTxn(date(2026, 3, 2), "FUEL MARKET", 3000, "Fuel"),
    FakeTxn(date(2026, 3, 3), "BOOKS", -1500, None),
]


def test_forms_cover_expected() -> None:
    for f in ("QZXCANARY", "VLMTEST", "4539148803436467", "4165550199", "M5V3L9"):
        assert f in FORMS


def _leaks(text: str) -> list[str]:
    up = text.upper()
    return [f for f in FORMS if f in up]


def _run(
    root: Path, txns: list[FakeTxn], caplog: pytest.LogCaptureFixture
) -> list[str]:
    db = root / "data" / "budget.db"
    cfg = Config((CANARIES["name"],), (), db, root / "data" / "rules.json")
    conn = connect(db)
    reports: list[ImportReport] = [
        import_bytes(data, conn, cfg)
        for data in (amex_csv(txns), rogers_csv(txns, pending=1), ofx_file(txns))
    ]
    stored = fetch_txns(conn)
    conn.close()
    found: list[str] = []
    for f in db.parent.iterdir():
        found += _leaks(f.read_bytes().decode("latin-1"))
    for t in stored:
        found += _leaks(" ".join(str(getattr(t, s)) for s in t.__slots__))
    found += _leaks(repr(reports))
    found += _leaks(caplog.text)
    return found


def test_no_canary_anywhere_after_import(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    found = _run(tmp_path, TXNS, caplog)
    out, err = capsys.readouterr()
    assert found + _leaks(out + err) == []


@settings(deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(txns=fake_txns)
def test_no_canary_property(
    txns: list[FakeTxn],
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    with tempfile.TemporaryDirectory() as d:
        found = _run(Path(d), txns, caplog)
    out, err = capsys.readouterr()
    assert found + _leaks(out + err) == []


def test_statement_file_not_copied(tmp_path: Path) -> None:
    stmt = tmp_path / "statement.csv"
    stmt.write_bytes(amex_csv(TXNS))
    before = {p for p in tmp_path.rglob("*") if p.is_file()}
    db = tmp_path / "data" / "budget.db"
    conn = connect(db)
    import_bytes(
        stmt.read_bytes(),
        conn,
        Config((CANARIES["name"],), (), db, tmp_path / "data" / "rules.json"),
    )
    conn.close()
    after = {p for p in tmp_path.rglob("*") if p.is_file()}
    assert after - before == {db}
