import hashlib
from collections import Counter
from datetime import date


def make_txn_id(
    source: str, date: date, amount_cents: int, description: str, occurrence: int
) -> str:
    key = "\x1f".join(
        [source, date.isoformat(), str(amount_cents), description, str(occurrence)]
    )
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]


def assign_ids(source: str, items: list[tuple[date, int, str]]) -> list[str]:
    seen: Counter[tuple[date, int, str]] = Counter()
    ids = []
    for item in items:
        ids.append(make_txn_id(source, *item, seen[item]))
        seen[item] += 1
    return ids
