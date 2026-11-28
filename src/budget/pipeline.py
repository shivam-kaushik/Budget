import sqlite3
from dataclasses import dataclass

from budget.categorize.merchant import merchant_key
from budget.categorize.rules import categorize, load_user_rules
from budget.config import Config
from budget.ids import assign_ids
from budget.models import Category, CleanTxn
from budget.parsers.detect import parse_any
from budget.parsers.profiles import load_profiles
from budget.privacy.guard import PiiLeakError, find_pii
from budget.privacy.scrub import scrub
from budget.store.db import has_rows_in_range, insert_txns


@dataclass(frozen=True)
class RowChange:
    row_number: int
    cleaned: str
    removed: frozenset[str]


@dataclass(frozen=True)
class ImportReport:
    source: str
    parsed: int
    added: int
    skipped_duplicates: int
    skipped_pending: int
    overlap: bool
    changes: tuple[RowChange, ...]
    uncategorized: int


def import_bytes(data: bytes, conn: sqlite3.Connection, cfg: Config) -> ImportReport:
    """parse -> scrub -> guard all -> categorize -> overlap -> ids -> insert."""
    source, rows, skipped_pending = parse_any(data, load_profiles())
    terms = cfg.pii_terms()
    scrubbed = [scrub(r.description, terms) for r in rows]
    for r, s in zip(rows, scrubbed, strict=True):
        hits = find_pii(s.text, terms)
        if hits:
            raise PiiLeakError(r.row_number, [h.kind for h in hits])
    user_rules = load_user_rules(cfg.rules_path)
    merchants = [merchant_key(s.text) for s in scrubbed]
    cats = [
        categorize(s.text, m, r.bank_category, user_rules)
        for r, s, m in zip(rows, scrubbed, merchants, strict=True)
    ]
    dates = [r.date for r in rows]
    overlap = bool(rows) and has_rows_in_range(conn, source, min(dates), max(dates))
    ids = assign_ids(
        source,
        [(r.date, r.amount_cents, s.text) for r, s in zip(rows, scrubbed, strict=True)],
    )
    txns = [
        CleanTxn(i, source, r.date, s.text, m, r.amount_cents, c)
        for i, r, s, m, c in zip(ids, rows, scrubbed, merchants, cats, strict=True)
    ]
    added, dupes = insert_txns(conn, txns)
    changes = tuple(
        RowChange(r.row_number, s.text, s.removed)
        for r, s in zip(rows, scrubbed, strict=True)
        if s.removed
    )
    return ImportReport(
        source=source,
        parsed=len(rows),
        added=added,
        skipped_duplicates=dupes,
        skipped_pending=skipped_pending,
        overlap=overlap,
        changes=changes,
        uncategorized=cats.count(Category.UNCATEGORIZED),
    )
