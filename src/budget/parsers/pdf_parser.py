"""PDF statements: keep only lines shaped `date [date] description amount`.

Everything else on the page (name, address, card number, balances) is dropped
here, before scrubbing. Layout varies by bank, so this is heuristic: the
import report's row count is the check. Errors never quote statement text (P5).
"""

import io
import logging
import re
from collections import Counter
from datetime import date

from pypdf import PdfReader

from budget.models import RawRow
from budget.money import AmountError, parse_amount
from budget.parsers.errors import ParseError, UnknownFormatError

_MAX_PAGES = 200
_MONTHS = {
    m: i
    for i, m in enumerate(
        [
            "JAN",
            "FEB",
            "MAR",
            "APR",
            "MAY",
            "JUN",
            "JUL",
            "AUG",
            "SEP",
            "OCT",
            "NOV",
            "DEC",
        ],
        1,
    )
}
_MON = (
    r"(?:JAN(?:UARY)?|FEB(?:RUARY)?|MAR(?:CH)?|APR(?:IL)?|MAY|JUNE?|JULY?"
    r"|AUG(?:UST)?|SEP(?:T(?:EMBER)?)?|OCT(?:OBER)?|NOV(?:EMBER)?|DEC(?:EMBER)?)"
)
_YEAR = r"(?:19|20)\d\d"
_DATE = re.compile(
    rf"(?:(?P<iy>{_YEAR})-(?P<im>\d\d)-(?P<id>\d\d)"
    rf"|(?P<m1>{_MON})\.?\s+(?P<d1>\d{{1,2}})(?:,?\s+(?P<y1>{_YEAR}))?"
    rf"|(?P<d2>\d{{1,2}})\s+(?P<m2>{_MON})\.?(?:\s+(?P<y2>{_YEAR}))?)(?=\s)"
)
_AMOUNT = r"[-($]*[\d,]+\.\d{2}\)?(?:\s?CR)?"
_TAIL = re.compile(rf"^(?P<desc>.+?)\s+(?P<amt>{_AMOUNT})$")
# Not inside an amount: "2,024.50" and "$2000.00" are money, not years.
_YEARS = re.compile(rf"(?<![\d.,$]){_YEAR}(?![\d]|[.,]\d)")


def _parts(m: re.Match[str]) -> tuple[int, int, int | None]:
    if m["iy"]:
        return int(m["im"]), int(m["id"]), int(m["iy"])
    mon, day, year = (
        (m["m1"], m["d1"], m["y1"]) if m["m1"] else (m["m2"], m["d2"], m["y2"])
    )
    return _MONTHS[mon[:3]], int(day), int(year) if year else None


def _open(data: bytes) -> PdfReader | str:
    """Failure is a fixed message: pypdf errors may quote content."""
    try:
        logging.getLogger("pypdf").setLevel(logging.CRITICAL + 1)
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            return "PDF is password-protected; remove the password first"
        len(reader.pages)
    except Exception:  # any failure must not leak statement text
        return "could not read PDF"
    return reader


def _extract(reader: PdfReader, mode: str) -> list[str] | None:
    try:
        out: list[str] = []
        for page in reader.pages[:_MAX_PAGES]:
            out += (page.extract_text(extraction_mode=mode) or "").splitlines()  # type: ignore[arg-type]
    except Exception:  # any failure must not leak statement text
        return None
    return [" ".join(ln.split()).upper() for ln in out]


def _year(month: int, years: list[int], wraps: bool) -> int:
    if not years:
        raise UnknownFormatError("a date has no year and the PDF shows none to use")
    # The latest year printed is the statement's. Only a statement that spans a
    # New Year (it has both late-year and early-year dates) puts Oct-Dec a year back.
    return years[-1] - 1 if wraps and month >= 7 else years[-1]


def _tail_of(line: str, m: re.Match[str]) -> re.Match[str] | None:
    rest = line[m.end() :].lstrip()
    second = _DATE.match(rest)
    if second is not None:
        rest = rest[second.end() :].lstrip()
    return _TAIL.match(rest)


def _rows(lines: list[str]) -> list[RawRow]:
    # Never in the future: expiry or promo years are not the statement year.
    now = date.today().year
    years = sorted({int(y) for y in _YEARS.findall(" ".join(lines)) if int(y) <= now})
    rows: list[RawRow] = []
    bare = {
        _parts(m)[0]
        for ln in lines
        if (m := _DATE.match(ln)) and _parts(m)[2] is None and _tail_of(ln, m)
    }
    wraps = any(x >= 10 for x in bare) and any(x <= 3 for x in bare)
    for line in lines:
        m = _DATE.match(line)
        if m is None:
            continue
        tail = _tail_of(line, m)
        if tail is None:
            continue
        n = len(rows) + 1
        month, day, year = _parts(m)
        try:
            d = date(year or _year(month, years, wraps), month, day)
            if (
                year is None and d > date.today()
            ):  # a year-less date is never in the future
                d = date(d.year - 1, month, day)
        except ValueError:
            d = None
        if d is None:
            raise ParseError(n, "date")
        try:
            cents = parse_amount(tail["amt"])
        except AmountError:
            cents = None
        if cents is None:
            raise ParseError(n, "amount")
        rows.append(RawRow(n, d, tail["desc"], cents, None))
    return rows


def parse_pdf(data: bytes) -> list[RawRow]:
    reader = _open(data)
    if isinstance(reader, str):
        raise UnknownFormatError(reader)
    for mode in ("plain", "layout"):
        lines = _extract(reader, mode)
        if lines is None:
            raise UnknownFormatError("could not read PDF")
        if rows := _rows(lines):
            return rows
    raise UnknownFormatError("no transactions found in PDF")


def _shape(line: str) -> str:
    """Letters -> A, digits -> 9, runs collapsed: layout only, no statement text."""
    return re.sub(r"(.)\1+", r"\1", re.sub(r"[^\W\d_]", "A", re.sub(r"\d", "9", line)))


def diagnose_pdf(data: bytes) -> str:
    """Counts and masked line shapes only, to see why rows are missing (P5)."""
    reader = _open(data)
    if isinstance(reader, str):
        return reader
    lines = _extract(reader, "plain")
    if lines is None:
        return "could not read PDF"
    years = sorted({int(y) for y in _YEARS.findall(" ".join(lines))})
    try:
        rows = _rows(lines)
    except (ParseError, UnknownFormatError):
        rows = []
    dated = [(ln, m) for ln in lines if (m := _DATE.match(ln))]
    unparsed = Counter(_shape(ln) for ln, m in dated if _tail_of(ln, m) is None)
    months = Counter(r.date.strftime("%Y-%m") for r in rows)
    out = [
        f"years seen: {', '.join(map(str, years)) or 'none'}",
        f"rows parsed: {len(rows)}",
        f"dated lines not parsed: {sum(unparsed.values())}",
    ]
    out += [f"{m}: {n}" for m, n in sorted(months.items())]
    out += [f"  x{n} {shape}" for shape, n in unparsed.most_common(10)]
    return "\n".join(out)
