import csv
import datetime
import io
from itertools import islice

from budget.models import RawRow
from budget.money import AmountError, parse_amount
from budget.parsers.errors import ParseError, UnknownFormatError
from budget.parsers.profiles import Profile


def _decode(data: bytes, encoding: str) -> str | None:
    try:
        return data.decode(encoding)  # strict
    except UnicodeDecodeError:
        return None


def _read(
    text: str, skip: int
) -> tuple[list[str] | None, list[dict[str, str | None]]] | None:
    """csv errors can quote content, so report failure as None, never the error."""
    try:
        reader = csv.DictReader(islice(io.StringIO(text, newline=""), skip, None))
        names = reader.fieldnames
        return (None if names is None else list(names)), list(reader)
    except csv.Error:
        return None


def _date(text: str, fmt: str) -> datetime.date | None:
    try:
        return datetime.datetime.strptime(text, fmt).date()
    except ValueError:
        return None


def _amount(text: str) -> int | None:
    try:
        return parse_amount(text)
    except AmountError:
        return None


def parse_csv(data: bytes, profile: Profile) -> tuple[list[RawRow], int]:
    """Read only the profile's whitelisted columns; return rows and #pending skipped.

    Errors are raised outside any except block so no content-bearing context chains.
    """
    text = _decode(data, profile.encoding)
    if text is None:
        raise UnknownFormatError(f"statement is not valid {profile.encoding}")
    read = _read(text, profile.skip_lines)
    if read is None:
        raise UnknownFormatError("statement is not valid CSV")
    fieldnames, records = read
    if fieldnames is None:
        return [], 0
    cols = [
        profile.date_column,
        profile.description_column,
        profile.amount_column,
        *(c for c in (profile.category_column, profile.status_column) if c),
    ]
    if not set(cols) <= set(fieldnames):
        raise UnknownFormatError("statement columns do not match profile")

    rows: list[RawRow] = []
    skipped = 0
    for n, row in enumerate(records, 1):
        if not any(row.values()):
            continue
        if profile.status_column:
            status = (row[profile.status_column] or "").strip().upper()
            if status in profile.skip_statuses:
                skipped += 1
                continue
        when = _date(row[profile.date_column] or "", profile.date_format)
        if when is None:
            raise ParseError(n, profile.date_column)
        cents = _amount(row[profile.amount_column] or "")
        if cents is None:
            raise ParseError(n, profile.amount_column)
        category = row[profile.category_column] if profile.category_column else None
        rows.append(
            RawRow(
                n,
                when,
                row[profile.description_column] or "",
                cents * profile.charge_sign,
                (category or "").strip() or None,
            )
        )
    return rows, skipped
