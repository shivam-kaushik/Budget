"""Last-line PII guard: re-check scrubbed descriptions; any hit aborts the import."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

CARD_RE = re.compile(r"(?:\d[ -]?){13,19}")
DIGITS_RE = re.compile(r"\d{6,}")
EMAIL_RE = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
PHONE_RE = re.compile(
    r"(?<!\d)(?:\+?1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3}[ .-]?\d{4}(?!\d)"
)
POSTAL_RE = re.compile(r"\b[A-Z]\d[A-Z][ -]?\d[A-Z]\d\b", re.IGNORECASE)

Kind = Literal["card", "digits", "email", "phone", "postal", "name"]


def name_re(name: str) -> re.Pattern[str]:
    return re.compile(rf"\b{re.escape(name)}\b", re.IGNORECASE)


def luhn_valid(digits: str) -> bool:
    if not 13 <= len(digits) <= 19:
        return False
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return total % 10 == 0


@dataclass(frozen=True)
class PiiHit:
    kind: Kind


class PiiLeakError(Exception):
    def __init__(self, row_number: int, kinds: list[str]) -> None:
        super().__init__(
            f"PII detected in row {row_number}: {', '.join(sorted(kinds))}"
        )


def _card(text: str) -> bool:
    return any(luhn_valid(re.sub(r"\D", "", m.group())) for m in CARD_RE.finditer(text))


def find_pii(text: str, names: Sequence[str]) -> list[PiiHit]:
    kinds: list[Kind] = []
    if _card(text):
        kinds.append("card")
    for kind, pat in (
        ("digits", DIGITS_RE),
        ("email", EMAIL_RE),
        ("phone", PHONE_RE),
        ("postal", POSTAL_RE),
    ):
        if pat.search(text):
            kinds.append(kind)  # type: ignore[arg-type]
    if any(len(n) >= 2 and name_re(n).search(text) for n in names):
        kinds.append("name")
    return [PiiHit(k) for k in kinds]
