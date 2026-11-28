import csv
import datetime
import io
from itertools import islice

from budget.models import RawRow
from budget.money import AmountError, parse_amount
from budget.parsers.errors import ParseError, UnknownFormatError
from budget.parsers.profiles import Profile


def parse_csv(data: bytes, profile: Profile) -> tuple[list[RawRow], int]:
    """Read only the profile's whitelisted columns; return rows and #pending skipped."""
    text = data.decode(profile.encoding)  # strict
    lines = io.StringIO(text, newline="")
    reader = csv.DictReader(islice(lines, profile.skip_lines, None))
    if reader.fieldnames is None:
        return [], 0
    cols = [
        profile.date_column,
        profile.description_column,
        profile.amount_column,
        *(c for c in (profile.category_column, profile.status_column) if c),
    ]
    if not set(cols) <= set(reader.fieldnames):
        raise UnknownFormatError("statement columns do not match profile")

    rows: list[RawRow] = []
    skipped = 0
    for n, row in enumerate(reader, 1):
        if not any(row.values()):
            continue
        if profile.status_column:
            status = (row[profile.status_column] or "").strip().upper()
            if status in profile.skip_statuses:
                skipped += 1
                continue
        try:
            when = datetime.datetime.strptime(
                row[profile.date_column] or "", profile.date_format
            ).date()
        except ValueError:
            raise ParseError(n, profile.date_column) from None
        try:
            cents = parse_amount(row[profile.amount_column] or "")
        except AmountError:
            raise ParseError(n, profile.amount_column) from None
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
