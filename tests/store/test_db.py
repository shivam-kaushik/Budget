import sqlite3
import stat
from contextlib import closing
from datetime import date
from pathlib import Path
from typing import cast

import pytest
from factories import fake_txns
from hypothesis import given

from budget.ids import assign_ids
from budget.models import Category, CleanTxn
from budget.store.db import (
    connect,
    fetch_txns,
    has_rows_in_range,
    insert_txns,
    recategorize_uncategorized,
    set_category,
    uncategorized_merchants,
)


def mk(
    items: list[tuple[date, int, str]],
    cat: Category = Category.UNCATEGORIZED,
    source: str = "s",
) -> list[CleanTxn]:
    ids = assign_ids(source, items)
    return [
        CleanTxn(i, source, d, desc, desc.split()[0], amt, cat)
        for i, (d, amt, desc) in zip(ids, items, strict=True)
    ]


def test_identical_rows_in_one_file_both_kept(tmp_db_path: Path) -> None:
    with closing(connect(tmp_db_path)) as conn:
        row = (date(2025, 1, 1), 500, "COFFEE")
        txns = mk([row, row])
        assert txns[0].id != txns[1].id
        assert insert_txns(conn, txns) == (2, 0)
        assert insert_txns(conn, txns) == (0, 2)


@given(fake_txns)
def test_reimport_adds_zero(fakes: list) -> None:  # type: ignore[type-arg]
    with closing(connect(Path(":memory:"))) as conn:
        txns = mk([(f.date, f.amount_cents, f.merchant) for f in fakes])
        insert_txns(conn, txns)
        assert insert_txns(conn, txns)[0] == 0


def test_pragmas_set(tmp_db_path: Path) -> None:
    with closing(connect(tmp_db_path)) as conn:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "delete"
        assert conn.execute("PRAGMA secure_delete").fetchone()[0] == 1
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_db_file_mode_0600(tmp_db_path: Path) -> None:
    connect(tmp_db_path).close()
    assert stat.S_IMODE(tmp_db_path.stat().st_mode) == 0o600
    assert stat.S_IMODE(tmp_db_path.parent.stat().st_mode) == 0o700


def test_loose_existing_file_tightened(tmp_db_path: Path) -> None:
    tmp_db_path.parent.mkdir()
    tmp_db_path.touch(mode=0o644)
    tmp_db_path.chmod(0o644)
    connect(tmp_db_path).close()
    assert stat.S_IMODE(tmp_db_path.stat().st_mode) == 0o600


def test_fetch_roundtrip_types(tmp_db_path: Path) -> None:
    with closing(connect(tmp_db_path)) as conn:
        txns = mk([(date(2025, 2, 3), -700, "REFUND SHOP")], Category.SHOPPING)
        insert_txns(conn, txns)
        assert fetch_txns(conn) == txns


def test_set_category_updates_all_rows_for_merchant(tmp_db_path: Path) -> None:
    with closing(connect(tmp_db_path)) as conn:
        insert_txns(
            conn,
            mk(
                [
                    (date(2025, 1, 1), 1, "AAA"),
                    (date(2025, 1, 2), 2, "AAA"),
                    (date(2025, 1, 3), 3, "BBB"),
                ]
            ),
        )
        assert set_category(conn, "AAA", Category.DINING) == 2
        cats = {t.merchant: t.category for t in fetch_txns(conn)}
        assert cats == {"AAA": Category.DINING, "BBB": Category.UNCATEGORIZED}


def test_uncategorized_merchants_order(tmp_db_path: Path) -> None:
    with closing(connect(tmp_db_path)) as conn:
        d = date(2025, 1, 1)
        insert_txns(
            conn,
            mk([(d, 1, "BBB"), (d, 2, "AAA"), (d, 3, "CCC"), (d, 4, "CCC")])
            + mk([(d, 5, "DDD")], Category.DINING),
        )
        assert uncategorized_merchants(conn) == [("CCC", 2), ("AAA", 1), ("BBB", 1)]


def test_has_rows_in_range(tmp_db_path: Path) -> None:
    with closing(connect(tmp_db_path)) as conn:
        insert_txns(conn, mk([(date(2025, 1, 10), 1, "A")]))
        assert has_rows_in_range(conn, "s", date(2025, 1, 10), date(2025, 1, 20))
        assert has_rows_in_range(conn, "s", date(2025, 1, 1), date(2025, 1, 10))
        assert not has_rows_in_range(conn, "s", date(2025, 1, 11), date(2025, 1, 20))
        assert not has_rows_in_range(conn, "s", date(2025, 1, 1), date(2025, 1, 9))
        assert not has_rows_in_range(conn, "other", date(2025, 1, 1), date(2025, 1, 20))


def test_insert_is_atomic(tmp_db_path: Path) -> None:
    with closing(connect(tmp_db_path)) as conn:
        good, bad = mk([(date(2025, 1, 1), 1, "A"), (date(2025, 1, 2), 2, "B")])
        bad = CleanTxn(bad.id, "s", bad.date, "B", "B", 2**70, Category.DINING)
        with pytest.raises(OverflowError):
            insert_txns(conn, [good, bad])
        assert conn.execute("SELECT COUNT(*) FROM txns").fetchone()[0] == 0


def test_insert_constraint_violation_raises_and_rolls_back(tmp_db_path: Path) -> None:
    with closing(connect(tmp_db_path)) as conn:
        good, bad = mk([(date(2025, 1, 1), 1, "A"), (date(2025, 1, 2), 2, "B")])
        bad = CleanTxn(bad.id, "s", bad.date, cast(str, None), "B", 2, Category.DINING)
        with pytest.raises(sqlite3.IntegrityError):
            insert_txns(conn, [good, bad])
        assert conn.execute("SELECT COUNT(*) FROM txns").fetchone()[0] == 0


def test_memory_db_creates_no_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    connect(Path(":memory:")).close()
    assert list(tmp_path.iterdir()) == []


def test_connect_creates_missing_parent_dirs(tmp_path: Path) -> None:
    db = tmp_path / "a" / "b" / "budget.db"
    connect(db).close()
    assert db.is_file()


def test_recategorize_uncategorized_applies_rules(tmp_db_path: Path) -> None:
    d = date(2025, 1, 1)
    with closing(connect(tmp_db_path)) as conn:
        insert_txns(
            conn,
            mk([(d, 1, "LOBLAWS 12"), (d, 2, "ZZQX"), (d, 3, "MINE X")])
            + mk([(d, 4, "NETFLIX")], Category.DINING),
        )
        rules = {"MINE": Category.HEALTH}
        assert recategorize_uncategorized(conn, rules) == 2
        cats = {t.description: t.category for t in fetch_txns(conn)}
        assert cats == {
            "LOBLAWS 12": Category.GROCERIES,
            "ZZQX": Category.UNCATEGORIZED,
            "MINE X": Category.HEALTH,
            "NETFLIX": Category.DINING,
        }


def test_month_txns_and_set_txn_category_touch_one_row(tmp_db_path: Path) -> None:
    from budget.store.db import month_txns, set_txn_category

    with closing(connect(tmp_db_path)) as conn:
        txns = mk(
            [
                (date(2025, 1, 1), 1, "AAA"),
                (date(2025, 1, 9), 2, "AAA"),
                (date(2025, 2, 1), 3, "AAA"),
            ]
        )
        insert_txns(conn, txns)
        rows = month_txns(conn, "2025-01")
        assert [r[1] for r in rows] == ["2025-01-09", "2025-01-01"]  # newest first
        assert set_txn_category(conn, txns[0].id, Category.DINING) == 1
        assert set_txn_category(conn, "nope", Category.DINING) == 0
        cats = {t.date.day + 100 * t.date.month: t.category for t in fetch_txns(conn)}
        assert cats == {
            101: Category.DINING,
            109: Category.UNCATEGORIZED,
            201: Category.UNCATEGORIZED,
        }
