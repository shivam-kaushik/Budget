import dataclasses
from datetime import date

import pytest
from factories import (
    AMEX_HEADER,
    CANARIES,
    FakeTxn,
    amex_csv,
    fake_txns,
    rogers_csv,
)
from hypothesis import given

from budget.parsers.csv_parser import parse_csv
from budget.parsers.errors import ParseError, UnknownFormatError
from budget.parsers.profiles import Profile, load_profiles

PROFILES = {p.name: p for p in load_profiles()}
AMEX, ROGERS = PROFILES["amex_ca"], PROFILES["rogers"]
TXNS = [
    FakeTxn(date(2026, 3, 1), "COFFEE", 450, "Restaurants"),
    FakeTxn(date(2026, 3, 2), "REFUND", -1234, None),
]


def test_parse_amex_basic() -> None:
    rows, skipped = parse_csv(amex_csv(TXNS, inject_canaries=False), AMEX)
    assert skipped == 0
    assert [
        (r.row_number, r.date, r.description, r.amount_cents, r.bank_category)
        for r in rows
    ] == [
        (1, date(2026, 3, 1), "COFFEE", 450, None),
        (2, date(2026, 3, 2), "REFUND", -1234, None),
    ]


def test_parse_rogers_basic() -> None:
    rows, _ = parse_csv(rogers_csv(TXNS, inject_canaries=False), ROGERS)
    assert [(r.description, r.amount_cents, r.bank_category) for r in rows] == [
        ("COFFEE", 450, "Restaurants"),
        ("REFUND", -1234, None),
    ]


def test_parse_skips_pending_and_counts() -> None:
    rows, skipped = parse_csv(
        rogers_csv(TXNS, inject_canaries=False, pending=3), ROGERS
    )
    assert skipped == 3
    assert len(rows) == 2


def test_charge_sign_negative_profile() -> None:
    p = dataclasses.replace(AMEX, charge_sign=-1)
    rows, _ = parse_csv(amex_csv(TXNS, inject_canaries=False), p)
    assert [r.amount_cents for r in rows] == [-450, 1234]
    assert all(type(r.amount_cents) is int for r in rows)


@pytest.mark.parametrize(("profile", "make"), [(AMEX, amex_csv), (ROGERS, rogers_csv)])
def test_rawrow_never_contains_canary(profile: Profile, make: object) -> None:
    rows, _ = parse_csv(make(TXNS), profile)  # type: ignore[operator]
    assert len(rows) == 3
    for r in rows:
        for field in (r.bank_category, r.date, r.amount_cents, r.row_number):
            for c in CANARIES.values():
                assert c not in repr(field)


def _csv(*lines: str) -> bytes:
    return "\r\n".join(lines).encode()


def test_bad_amount_error_has_row_not_value() -> None:
    data = amex_csv(TXNS * 2, inject_canaries=False).decode("utf-8-sig")
    lines = data.splitlines()
    lines[4] = lines[4].replace("4.50", "abc").replace("-12.34", "abc")
    with pytest.raises(ParseError) as e:
        parse_csv("\r\n".join(lines).encode(), AMEX)
    assert str(e.value) == "could not parse Amount in row 4"
    assert e.value.__cause__ is None
    assert e.value.__context__ is None


def test_bad_date_error() -> None:
    hdr = ",".join(AMEX_HEADER)
    row = ["nope", "", "X", "", "", "1.00", "", "", ""]
    with pytest.raises(ParseError, match="could not parse Date in row 1"):
        parse_csv(_csv(hdr, ",".join(row)), AMEX)


def test_missing_column_raises_unknown_format() -> None:
    with pytest.raises(UnknownFormatError) as e:
        parse_csv(_csv("Foo,Bar", "SECRETVALUE,2"), AMEX)
    assert str(e.value) == "statement columns do not match profile"


def test_bom_and_crlf_handled() -> None:
    data = amex_csv(TXNS, inject_canaries=False)
    assert data.startswith(b"\xef\xbb\xbf")
    assert b"\r\n" in data
    assert len(parse_csv(data, AMEX)[0]) == 2


def test_empty_file_returns_empty() -> None:
    assert parse_csv(b"", AMEX) == ([], 0)


def test_skip_lines_preamble() -> None:
    p = dataclasses.replace(AMEX, skip_lines=2)
    body = amex_csv(TXNS, inject_canaries=False).removeprefix(b"\xef\xbb\xbf")
    rows, _ = parse_csv(b"junk\r\nmore junk\r\n" + body, p)
    assert len(rows) == 2


def test_blank_trailing_lines_ignored() -> None:
    body = amex_csv(TXNS, inject_canaries=False) + b"\r\n\r\n,,,\r\n"
    assert len(parse_csv(body, AMEX)[0]) == 2


def test_pending_rows_count_for_numbering() -> None:
    hdr = "Date,Merchant Name,Amount,Merchant Category Description,Activity Status"
    data = _csv(hdr, "2026-03-01,A,1.00,,PENDING", ",,,,", "2026-03-01,B,x,,approved")
    with pytest.raises(ParseError, match="Amount in row 3"):
        parse_csv(data, ROGERS)


@given(fake_txns)
def test_csv_roundtrip(txns: list[FakeTxn]) -> None:
    for profile, make in ((AMEX, amex_csv), (ROGERS, rogers_csv)):
        rows, _ = parse_csv(make(txns, inject_canaries=False), profile)
        assert [r.amount_cents for r in rows] == [t.amount_cents for t in txns]
        assert [r.date for r in rows] == [t.date for t in txns]
        assert sum(r.amount_cents for r in rows) == sum(t.amount_cents for t in txns)


def _chain(e: BaseException | None) -> list[BaseException]:
    out = []
    while e is not None:
        out.append(e)
        e = e.__cause__ or e.__context__
    return out


@pytest.mark.parametrize("bad", ["date", "amount"])
def test_parse_error_chain_has_no_content(bad: str) -> None:
    canary = CANARIES["name"]
    date_cell = canary if bad == "date" else "01 Mar. 2026"
    amt = canary if bad == "amount" else "1.00"
    row = [date_cell, "", "X", "", "", amt, "", "", ""]
    with pytest.raises(ParseError) as e:
        parse_csv(_csv(",".join(AMEX_HEADER), ",".join(row)), AMEX)
    err = e.value
    assert err.__context__ is None
    assert err.__cause__ is None
    assert canary not in str(err) + repr(err)


def test_invalid_encoding_is_static_error() -> None:
    with pytest.raises(UnknownFormatError) as e:
        parse_csv(b"\xff\xfe\xfa\xfb", AMEX)
    assert str(e.value) == "statement is not valid utf-8-sig"
    assert e.value.__context__ is None
    assert e.value.__cause__ is None


@pytest.mark.parametrize("where", ["header", "row"])
def test_csv_error_is_static(where: str) -> None:
    hdr = ",".join(AMEX_HEADER)
    big = "Z" * 200_000  # over csv field_size_limit
    data = f"{hdr}\r\nA,{big}\r\n" if where == "row" else f"{big}\r\n"
    with pytest.raises(UnknownFormatError) as e:
        parse_csv(data.encode(), AMEX)
    assert str(e.value) == "statement is not valid CSV"
    assert e.value.__context__ is None


def test_quoted_crlf_inside_description_is_kept() -> None:
    data = b'Date,Description,Amount\r\n01 Mar. 2026,"A\r\nB",4.50\r\n'
    assert [r.description for r in parse_csv(data, AMEX)[0]] == ["A\r\nB"]


MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct"]
MONTHS += ["Nov", "Dec"]
LONG = {"June": 6, "July": 7, "Sept": 9, "Sep": 9, "May": 5}


def _amex_date(cell: str) -> date:
    hdr = ",".join(AMEX_HEADER)
    row = [cell, "", "X", "", "", "1.00", "", "", ""]
    rows, _ = parse_csv(_csv(hdr, ",".join(row)), AMEX)
    return rows[0].date


@pytest.mark.parametrize(("n", "abbr"), list(enumerate(MONTHS, 1)))
@pytest.mark.parametrize("dot", [".", ""])
@pytest.mark.parametrize("case", [str, str.upper, str.lower])
def test_amex_month_abbreviations(n: int, abbr: str, dot: str, case: type) -> None:
    assert _amex_date(f"02 {case(abbr)}{dot} 2026") == date(2026, n, 2)


@pytest.mark.parametrize(("name", "n"), LONG.items())
@pytest.mark.parametrize("dot", [".", ""])
def test_amex_long_month_names(name: str, n: int, dot: str) -> None:
    assert _amex_date(f"15 {name}{dot} 2026") == date(2026, n, 15)


def test_amex_bad_month_still_static_error() -> None:
    with pytest.raises(ParseError) as e:
        _amex_date("02 Foo. 2026")
    assert str(e.value) == "could not parse Date in row 1"
    assert e.value.__cause__ is None
    assert e.value.__context__ is None


def test_rogers_iso_date_unaffected() -> None:
    rows, _ = parse_csv(rogers_csv(TXNS), ROGERS)
    assert rows[0].date == date(2026, 3, 1)
