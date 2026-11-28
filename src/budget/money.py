import re
from decimal import Decimal

# Comma grouping must be groups of 3; parens and CR each mark a credit.
# ASCII digits only; at most 15 integer digits keeps cents within int64.
_AMOUNT = re.compile(
    r"^(?P<open>\()?(?P<n1>-)?\$?(?P<n2>-)?"
    r"(?P<int>\d{1,3}(?:,\d{3})+|\d+)(?P<frac>\.\d{1,2})?"
    r"(?P<close>\))?(?P<cr>\s?CR)?$",
    re.ASCII,
)
_MAX_INT_DIGITS = 15


class AmountError(ValueError):
    def __init__(self) -> None:
        super().__init__("invalid amount")  # never echo the input (P5)


def parse_amount(text: str) -> int:
    m = _AMOUNT.match(text.strip().upper())
    if m is None or bool(m["open"]) != bool(m["close"]):
        raise AmountError
    if len(m["int"].replace(",", "")) > _MAX_INT_DIGITS:
        raise AmountError
    marks = sum(bool(m[g]) for g in ("open", "n1", "n2", "cr"))
    if marks > 1:
        raise AmountError
    cents = int(Decimal(m["int"].replace(",", "") + (m["frac"] or "")) * 100)
    return -cents if marks else cents


def fmt_cents(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    return f"{sign}${abs(cents) // 100:,}.{abs(cents) % 100:02d}"
