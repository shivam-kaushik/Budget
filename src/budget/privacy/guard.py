"""Last-line PII guard: re-check scrubbed descriptions; any hit aborts the import."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

# Digit groups joined by space/tab/dot/dash; card_spans() slices windows out of a run.
CARD_RE = re.compile(r"\d+(?:[ \t.-]+\d+)*")
DIGITS_RE = re.compile(r"\d{6,}")
EMAIL_RE = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
PHONE_RE = re.compile(
    r"(?<!\d)(?:\+?1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3}[ .-]?\d{4}(?!\d)"
)
POSTAL_RE = re.compile(r"\b[A-Z]\d[A-Z][ -]?\d[A-Z]\d\b", re.IGNORECASE)

Kind = Literal["card", "digits", "email", "phone", "postal", "name"]


def name_re(name: str) -> re.Pattern[str]:
    # Tokens may be glued or joined by any non-letters (digits, "_", punctuation);
    # edges are letter-only so "SHIVAM2024" and "SHIVAM_K" still match.
    body = r"[\W\d_]*".join(re.escape(t) for t in name.split())
    return re.compile(rf"(?<![^\W\d_]){body}(?![^\W\d_])", re.IGNORECASE)


def luhn_valid(digits: str) -> bool:
    if not 13 <= len(digits) <= 19:
        return False
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2:
            d = d * 2 - 9 if d > 4 else d * 2
        # -= is equivalent (-s % 10 == 0 iff s % 10 == 0); sums are covered by
        # test_luhn_known_valid/test_luhn_known_invalid/test_luhn_property.
        total += d  # pragma: no mutate
    return total % 10 == 0


@dataclass(frozen=True)
class PiiHit:
    kind: Kind


class PiiLeakError(Exception):
    def __init__(self, row_number: int, kinds: list[str]) -> None:
        super().__init__(
            f"PII detected in row {row_number}: {', '.join(sorted(kinds))}"
        )


def card_spans(text: str) -> list[tuple[int, int]]:
    """(start, end) spans of Luhn-valid cards, aligned to digit-group edges."""
    spans: list[tuple[int, int]] = []
    for run in CARD_RE.finditer(text):
        groups = [
            (run.start() + g.start(), run.start() + g.end())
            for g in re.finditer(r"\d+", run.group())
        ]
        i = 0
        # <= is equivalent (the extra pass has an empty range); group walking is
        # covered by test_card_spans_exact and test_card_with_adjacent_digits_property.
        while i < len(groups):  # pragma: no mutate
            # range(len) is equivalent (j < i windows slice to no digits); the window
            # start is covered by test_card_spans_exact (span begins at the card).
            for j in range(i, len(groups)):  # pragma: no mutate
                lo, hi = groups[i][0], groups[j][1]
                digits = re.sub(r"\D", "", text[lo:hi])
                # Bounds work only, so > 20 is equivalent: luhn_valid rejects >19
                # (test_luhn_length_bounds); 19 digits pass
                # (test_card_spans_nineteen_digit_card).
                if len(digits) > 19:  # pragma: no mutate
                    break
                if luhn_valid(digits):
                    spans.append((lo, hi))
                    i = j
                    break
            i += 1
    return spans


def find_pii(text: str, names: Sequence[str]) -> list[PiiHit]:
    kinds: list[Kind] = []
    if card_spans(text):
        kinds.append("card")
    others: tuple[tuple[Kind, re.Pattern[str]], ...] = (
        ("digits", DIGITS_RE),
        ("email", EMAIL_RE),
        ("phone", PHONE_RE),
        ("postal", POSTAL_RE),
    )
    for kind, pat in others:
        if pat.search(text):
            kinds.append(kind)
    if any(len(n) >= 2 and name_re(n.upper()).search(text) for n in names):
        kinds.append("name")
    return [PiiHit(k) for k in kinds]
