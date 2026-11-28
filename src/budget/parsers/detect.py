import csv
import io
from itertools import islice

from budget.models import RawRow
from budget.parsers.csv_parser import parse_csv
from budget.parsers.errors import UnknownFormatError
from budget.parsers.ofx_parser import parse_ofx
from budget.parsers.profiles import Profile

_UNKNOWN = "unrecognized statement format; expected one of: amex_ca, rogers, ofx"


def _matches(data: bytes, p: Profile) -> bool:
    """Decode/csv failures mean 'no match'; never surface the error."""
    try:
        text = data.decode(p.encoding)
        lines = islice(io.StringIO(text, newline=""), p.skip_lines, None)
        header = {c.strip() for c in next(csv.reader(lines), [])}
    except (UnicodeDecodeError, csv.Error):
        return False
    return {p.date_column, p.description_column, p.amount_column} <= header


def parse_any(data: bytes, profiles: list[Profile]) -> tuple[str, list[RawRow], int]:
    head = data[:512].upper()
    if b"OFXHEADER" in head or b"<OFX>" in head:
        source, rows = parse_ofx(data)
        return source, rows, 0
    for p in profiles:
        if _matches(data, p):
            rows, skipped = parse_csv(data, p)
            return p.name, rows, skipped
    raise UnknownFormatError(_UNKNOWN)
