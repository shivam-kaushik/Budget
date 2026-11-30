import sqlite3
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest
from factories import CANARIES, FakeTxn, amex_csv, rogers_csv

import budget.pipeline
from budget.categorize.rules import save_user_rule
from budget.config import Config
from budget.models import Category
from budget.parsers.errors import ParseError
from budget.pipeline import ImportReport, RowChange, import_bytes
from budget.privacy.guard import PiiLeakError, find_pii
from budget.privacy.scrub import ScrubResult
from budget.store.db import connect, fetch_txns

TXNS = [
    FakeTxn(date(2026, 3, 1), "COFFEE", 450, None),
    FakeTxn(date(2026, 3, 2), "ZZQX THING", 1200, None),
    FakeTxn(date(2026, 3, 3), f"AMZN {CANARIES['card']}", 999, None),
    FakeTxn(date(2026, 3, 4), "PAYPAL *QZXCANARY V", 2000, None),
]


@pytest.fixture
def cfg(tmp_db_path: Path, tmp_rules_path: Path) -> Config:
    return Config((CANARIES["name"],), (), tmp_db_path, tmp_rules_path)


@pytest.fixture
def conn(cfg: Config) -> Iterator[sqlite3.Connection]:
    c = connect(cfg.db_path)
    yield c
    c.close()


def _count(conn: sqlite3.Connection) -> int:
    n: int = conn.execute("SELECT COUNT(*) FROM txns").fetchone()[0]
    return n


def test_import_amex_counts(conn: sqlite3.Connection, cfg: Config) -> None:
    r = import_bytes(amex_csv(TXNS), conn, cfg)
    assert isinstance(r, ImportReport)
    assert (r.source, r.parsed, r.added, r.skipped_duplicates) == ("amex_ca", 5, 5, 0)
    assert (r.skipped_pending, r.overlap) == (0, False)
    assert _count(conn) == 5


def test_import_rogers_skips_pending(conn: sqlite3.Connection, cfg: Config) -> None:
    r = import_bytes(rogers_csv(TXNS, pending=2), conn, cfg)
    assert (r.source, r.parsed, r.added, r.skipped_pending) == ("rogers", 5, 5, 2)


def test_zero_rows_no_overlap(conn: sqlite3.Connection, cfg: Config) -> None:
    r = import_bytes(rogers_csv([], inject_canaries=False, pending=1), conn, cfg)
    assert (r.parsed, r.added, r.skipped_pending, r.overlap) == (0, 0, 1, False)
    assert r.changes == ()


def test_report_changes_have_no_original_text(
    conn: sqlite3.Connection, cfg: Config
) -> None:
    r = import_bytes(amex_csv(TXNS), conn, cfg)
    by_row = {c.row_number: c for c in r.changes}
    # COFFEE and ZZQX THING are clean, so they produce no RowChange.
    assert sorted(by_row) == [3, 4, 5]
    assert by_row[3] == RowChange(3, "AMZN [CARD]", frozenset({"card"}))
    # Owner-name token alone ("QZXCANARY") is scrubbed via Config.pii_terms().
    assert by_row[4] == RowChange(4, "PAYPAL *[PERSON] V", frozenset({"person"}))
    assert by_row[5].removed == frozenset({"person"})
    for c in r.changes:
        assert find_pii(c.cleaned, cfg.pii_terms()) == []
        assert not any(v.upper() in c.cleaned for v in CANARIES.values())


def test_overlap_flag_when_same_source_range_exists(
    conn: sqlite3.Connection, cfg: Config
) -> None:
    assert import_bytes(amex_csv(TXNS), conn, cfg).overlap is False
    again = import_bytes(amex_csv(TXNS), conn, cfg)
    assert (again.overlap, again.added, again.skipped_duplicates) == (True, 0, 5)
    other = import_bytes(rogers_csv(TXNS), conn, cfg)
    assert other.overlap is False


def test_parse_error_writes_nothing(conn: sqlite3.Connection, cfg: Config) -> None:
    import_bytes(amex_csv(TXNS[:1]), conn, cfg)
    before = _count(conn)
    bad = amex_csv(TXNS).replace(b"12.00", b"12.0x")
    with pytest.raises(ParseError):
        import_bytes(bad, conn, cfg)
    assert _count(conn) == before


def test_guard_hit_writes_nothing(
    conn: sqlite3.Connection, cfg: Config, monkeypatch: pytest.MonkeyPatch
) -> None:
    def identity(desc: str, names: object) -> ScrubResult:
        return ScrubResult(desc.upper(), frozenset())

    monkeypatch.setattr(budget.pipeline, "scrub", identity)
    with pytest.raises(PiiLeakError) as ei:
        import_bytes(amex_csv(TXNS), conn, cfg)
    assert str(ei.value) == "PII detected in row 3: card"
    assert ei.value.__context__ is None
    assert ei.value.__cause__ is None
    assert _count(conn) == 0


def test_user_rules_applied_on_import(conn: sqlite3.Connection, cfg: Config) -> None:
    save_user_rule(cfg.rules_path, "ZZQX THING", Category.HEALTH)
    save_user_rule(cfg.rules_path, "COFFEE", Category.GROCERIES)
    import_bytes(amex_csv(TXNS), conn, cfg)
    cats = {t.merchant: t.category for t in fetch_txns(conn)}
    assert cats["ZZQX THING"] == Category.HEALTH
    assert cats["COFFEE"] == Category.GROCERIES


def test_uncategorized_count(conn: sqlite3.Connection, cfg: Config) -> None:
    r = import_bytes(amex_csv(TXNS), conn, cfg)
    stored = [t for t in fetch_txns(conn) if t.category == Category.UNCATEGORIZED]
    assert r.uncategorized == len(stored) == 2  # ZZQX THING, AMZN [CARD]
    again = import_bytes(amex_csv(TXNS), conn, cfg)
    assert again.uncategorized == 2  # counts parsed rows, not newly added


def test_bank_category_used_when_no_rule_matches(
    conn: sqlite3.Connection, cfg: Config
) -> None:
    txn = FakeTxn(date(2026, 3, 1), "ZZQX PLACE", 900, "Restaurants")
    import_bytes(rogers_csv([txn]), conn, cfg)
    cats = {t.merchant: t.category for t in fetch_txns(conn)}
    assert cats["ZZQX PLACE"] == Category.DINING


def test_second_card_adds_to_first_in_same_month(
    conn: sqlite3.Connection, cfg: Config
) -> None:
    from budget.analytics import month_total_cents, to_frame

    amex = [
        FakeTxn(date(2026, 7, d), f"STORE {d}", 1000 + d, None) for d in range(1, 11)
    ]
    rogers = [
        FakeTxn(date(2026, 7, 5), "ROG ONE", 700, None),
        FakeTxn(date(2026, 7, 9), "ROG TWO", 800, None),
    ]
    import_bytes(amex_csv(amex, inject_canaries=False), conn, cfg)
    r = import_bytes(rogers_csv(rogers, inject_canaries=False), conn, cfg)
    assert (r.source, r.added, r.overlap) == ("rogers", 2, False)
    assert _count(conn) == 12
    df = to_frame(fetch_txns(conn))
    assert sorted(df["source"].unique()) == ["amex_ca", "rogers"]
    assert month_total_cents(df, "2026-07") == sum(
        t.amount_cents for t in amex + rogers
    )


def test_second_pdf_adds_to_first_pdf(conn: sqlite3.Connection, cfg: Config) -> None:
    from factories import pdf_file

    hdr = ["Transactions"]
    amex = [f"Jul {d} Jul {d} STORE {d} {10 + d}.00" for d in range(1, 11)]
    rog = ["Jul 5 Jul 6 ROG ONE 7.00", "Jul 9 Jul 10 ROG TWO 8.00"]
    year = ["Statement period Jul 1, 2026 to Jul 31, 2026"]
    import_bytes(pdf_file([year + hdr + amex]), conn, cfg)
    r = import_bytes(pdf_file([year + hdr + rog]), conn, cfg)
    assert r.added == 2
    assert _count(conn) == 12
