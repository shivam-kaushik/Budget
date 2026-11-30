from budget.models import RawRow
from budget.parsers.csv_parser import parse_csv, read_csv
from budget.parsers.errors import UnknownFormatError
from budget.parsers.ofx_parser import parse_ofx
from budget.parsers.pdf_parser import parse_pdf
from budget.parsers.profiles import Profile

_UNKNOWN = "unrecognized statement format; expected one of: amex_ca, rogers, ofx, pdf"


def _matches(data: bytes, p: Profile) -> bool:
    """Decode/csv failures mean 'no match'; never surface the error."""
    try:
        text = data.decode(p.encoding)
    except UnicodeDecodeError:
        return False
    read = read_csv(text, p.skip_lines)
    header = set(read[0] or []) if read else set()
    return {p.date_column, p.description_column, p.amount_column} <= header


def parse_any(data: bytes, profiles: list[Profile]) -> tuple[str, list[RawRow], int]:
    if b"%PDF-" in data[:1024]:
        return "pdf", parse_pdf(data), 0
    head = data[:512].upper()
    if b"OFXHEADER" in head or b"<OFX>" in head:
        source, rows = parse_ofx(data)
        return source, rows, 0
    for p in profiles:
        if _matches(data, p):
            rows, skipped = parse_csv(data, p)
            return p.name, rows, skipped
    raise UnknownFormatError(_UNKNOWN)
