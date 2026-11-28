"""Description scrubber: replace PII in a transaction description with tokens."""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from budget.privacy.guard import (
    DIGITS_RE,
    EMAIL_RE,
    PHONE_RE,
    POSTAL_RE,
    card_spans,
    name_re,
)

P2P_RE = re.compile(r"INTERAC|SEND MONEY|ETRANSFER|\bE[- ]?(?:TRANSFER|TFR|TRF)\b")
MASKED_CARD_RE = re.compile(r"[X*•·]{2,}[ -]?\d{2,4}(?!\d)")
_SUBS = (
    ("email", EMAIL_RE, "[EMAIL]"),
    ("phone", PHONE_RE, "[PHONE]"),
    ("postal", POSTAL_RE, "[POSTAL]"),
    ("digits", DIGITS_RE, "[NUM]"),
)
# A replacement can join neighbours into new PII (e.g. "A@B416 555 0199.C"),
# so passes repeat to a fixpoint. The cap only bites for names that match
# token text (e.g. "PERSON"), which the guard then rejects.
_MAX_PASSES = 8


@dataclass(frozen=True)
class ScrubResult:
    text: str
    removed: frozenset[str]


P2P = ScrubResult("E-TRANSFER [PERSON]", frozenset({"person"}))


def _pass(s: str, names: list[re.Pattern[str]], removed: set[str]) -> str:
    # Full cards first: a mask prefix must not swallow a real card's first group.
    spans = card_spans(s)
    for lo, hi in reversed(spans):
        s = s[:lo] + "[CARD]" + s[hi:]
    s, n = MASKED_CARD_RE.subn("[CARD]", s)
    if n or spans:
        removed.add("card")
    for kind, pat, token in _SUBS:
        s, n = pat.subn(token, s)
        if n:
            removed.add(kind)
    for pat in names:
        s, n = pat.subn("[PERSON]", s)
        if n:
            removed.add("person")
    return s


def scrub(desc: str, names: Sequence[str]) -> ScrubResult:
    # Uppercase and collapse first so detection sees exactly what is stored.
    s = " ".join(desc.upper().split())
    if P2P_RE.search(s):
        return P2P
    # Blank names would compile to an empty pattern that matches everywhere.
    pats = [name_re(n.upper()) for n in names if len(n) >= 2 and n.split()]
    removed: set[str] = set()
    for _ in range(_MAX_PASSES):
        new = _pass(s, pats, removed)
        if new == s:
            break
        s = new
    # A token can open a new word edge ("1E TRF" -> "[NUM]E TRF"); stay idempotent.
    if P2P_RE.search(s):
        return P2P
    return ScrubResult(" ".join(s.split()), frozenset(removed))
