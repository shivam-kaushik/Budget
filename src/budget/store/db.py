import os
import sqlite3
from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path

from budget.categorize.rules import categorize
from budget.models import Category, CleanTxn

_SCHEMA = """
CREATE TABLE IF NOT EXISTS txns(
  id TEXT NOT NULL PRIMARY KEY, source TEXT NOT NULL, date TEXT NOT NULL,
  description TEXT NOT NULL, merchant TEXT NOT NULL,
  amount_cents INTEGER NOT NULL, category TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_txns_source_date ON txns(source, date);
"""


def connect(path: Path) -> sqlite3.Connection:
    if str(path) != ":memory:":
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        # Create with 0600 before sqlite opens it so it is never world-readable.
        os.close(os.open(path, os.O_CREAT | os.O_WRONLY, 0o600))
        path.chmod(0o600)
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA journal_mode=DELETE")
    conn.execute("PRAGMA secure_delete=ON")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(_SCHEMA)
    return conn


def insert_txns(conn: sqlite3.Connection, txns: Sequence[CleanTxn]) -> tuple[int, int]:
    added = 0
    with conn:  # one transaction: any exception rolls back everything
        for t in txns:
            added += conn.execute(
                "INSERT INTO txns (id, source, date, description, merchant,"
                " amount_cents, category)"
                " VALUES (?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING",
                (
                    t.id,
                    t.source,
                    t.date.isoformat(),
                    t.description,
                    t.merchant,
                    t.amount_cents,
                    str(t.category.value),
                ),
            ).rowcount
    return added, len(txns) - added


def fetch_txns(conn: sqlite3.Connection) -> list[CleanTxn]:
    rows = conn.execute(
        "SELECT id, source, date, description, merchant, amount_cents, category"
        " FROM txns ORDER BY date, id"
    )
    return [
        CleanTxn(i, s, date.fromisoformat(d), desc, m, a, Category(c))
        for i, s, d, desc, m, a, c in rows
    ]


def set_category(conn: sqlite3.Connection, merchant: str, category: Category) -> int:
    with conn:
        return conn.execute(
            "UPDATE txns SET category=? WHERE merchant=?",
            (str(category.value), merchant),
        ).rowcount


def month_txns(
    conn: sqlite3.Connection, month: str
) -> list[tuple[str, str, str, int, str]]:
    """(id, date, description, amount_cents, category) for one YYYY-MM, newest first."""
    rows = conn.execute(
        "SELECT id, date, description, amount_cents, category FROM txns"
        " WHERE substr(date, 1, 7)=? ORDER BY date DESC, id",
        (month,),
    )
    return [(i, d, desc, a, c) for i, d, desc, a, c in rows]


def set_txn_category(conn: sqlite3.Connection, txn_id: str, category: Category) -> int:
    """One row only; set_category changes every row of a merchant."""
    with conn:
        return conn.execute(
            "UPDATE txns SET category=? WHERE id=?", (str(category.value), txn_id)
        ).rowcount


def recategorize_uncategorized(
    conn: sqlite3.Connection, user_rules: Mapping[str, Category]
) -> int:
    rows = conn.execute(
        "SELECT id, description, merchant FROM txns WHERE category=?",
        (str(Category.UNCATEGORIZED.value),),
    ).fetchall()
    updates = [
        (str(cat.value), i)
        for i, desc, m in rows
        if (cat := categorize(desc, m, None, user_rules)) != Category.UNCATEGORIZED
    ]
    with conn:
        conn.executemany("UPDATE txns SET category=? WHERE id=?", updates)
    return len(updates)


def uncategorized_merchants(conn: sqlite3.Connection) -> list[tuple[str, int]]:
    rows = conn.execute(
        "SELECT merchant, COUNT(*) AS n FROM txns WHERE category=?"
        " GROUP BY merchant ORDER BY n DESC, merchant",
        (str(Category.UNCATEGORIZED.value),),
    )
    return [(m, n) for m, n in rows]


def has_rows_in_range(
    conn: sqlite3.Connection, source: str, start: date, end: date
) -> bool:
    return (
        conn.execute(
            "SELECT 1 FROM txns WHERE source=? AND date BETWEEN ? AND ? LIMIT 1",
            (source, start.isoformat(), end.isoformat()),
        ).fetchone()
        is not None
    )
