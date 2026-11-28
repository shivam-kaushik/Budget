import logging
import re
from datetime import date

import pytest
from factories import CANARIES, FakeTxn, fake_txns, ofx_file
from hypothesis import given

from budget.parsers.errors import ParseError
from budget.parsers.ofx_parser import parse_ofx

TXNS = [
    FakeTxn(date(2026, 3, 1), "COFFEE", 450, None),
    FakeTxn(date(2026, 3, 2), "REFUND", -1234, None),
]


@pytest.mark.parametrize(
    ("org", "source"),
    [
        ("ROGERS BANK", "rogers"),
        ("rogers bank", "rogers"),
        ("AMEX CANADA", "amex_ca"),
        ("American Express", "amex_ca"),
        ("SOME CU", "ofx"),
    ],
)
def test_ofx_source(org: str, source: str) -> None:
    assert parse_ofx(ofx_file(TXNS, org=org))[0] == source


def test_ofx_amount_sign() -> None:
    _, rows = parse_ofx(ofx_file(TXNS))
    assert [
        (r.row_number, r.date, r.description, r.amount_cents, r.bank_category)
        for r in rows
    ] == [
        (1, date(2026, 3, 1), "COFFEE", 450, None),
        (2, date(2026, 3, 2), "REFUND", -1234, None),
    ]


def test_ofx_ignores_memo_and_acctid() -> None:
    _, rows = parse_ofx(ofx_file(TXNS))
    text = repr(rows)
    for canary in CANARIES.values():
        assert canary not in text
        assert canary.replace(" ", "") not in text


def test_ofx_empty_banktranlist() -> None:
    assert parse_ofx(ofx_file([])) == ("rogers", [])


def test_ofx_missing_name_is_empty() -> None:
    data = ofx_file(TXNS).replace(b"<NAME>COFFEE", b"")
    assert parse_ofx(data)[1][0].description == ""


def test_ofx_half_cent_rounds_half_up() -> None:
    data = ofx_file(TXNS).replace(b"<TRNAMT>-4.50", b"<TRNAMT>-4.505")
    assert parse_ofx(data)[1][0].amount_cents == 451


@pytest.mark.parametrize(
    "bad",
    [
        b"",
        b"not ofx at all",
        ofx_file(TXNS).replace(b"20260301", b"garbage"),
        ofx_file(TXNS).replace(b"<TRNAMT>-4.50", b"<TRNAMT>abc"),
        ofx_file(TXNS).replace(b"<DTPOSTED>20260301", b""),
    ],
)
def test_ofx_malformed_raises_parse_error(bad: bytes) -> None:
    with pytest.raises(ParseError) as exc:
        parse_ofx(bad)
    assert str(exc.value) == "could not parse OFX in row 0"


def test_ofx_malformed_leaks_nothing() -> None:
    secret = CANARIES["card"]
    bad = ofx_file(TXNS).replace(b"<TRNAMT>-4.50", b"<TRNAMT>" + secret.encode())
    with pytest.raises(ParseError) as exc:
        parse_ofx(bad + secret.encode())
    e = exc.value
    assert e.__cause__ is None
    assert e.__context__ is None
    assert secret not in str(e) + repr(e)


@given(fake_txns)
def test_ofx_roundtrip(txns: list[FakeTxn]) -> None:
    _, rows = parse_ofx(ofx_file(txns))
    assert [(r.date, r.amount_cents, r.description) for r in rows] == [
        (t.date, t.amount_cents, t.merchant[:32]) for t in txns
    ]


_FORMS = (
    {v.upper() for v in CANARIES.values()}
    | {re.sub(r"\D", "", CANARIES[k]) for k in ("card", "phone", "ref")}
    | {CANARIES["postal"].replace(" ", "")}
)


def _debug_everywhere(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    caplog.set_level(logging.DEBUG, logger="ofxtools")


def test_ofx_debug_logging_leaks_no_canary(caplog: pytest.LogCaptureFixture) -> None:
    _debug_everywhere(caplog)
    parse_ofx(ofx_file(TXNS))
    assert not [f for f in _FORMS if f in caplog.text.upper()]


def test_ofx_malformed_debug_logging_leaks_no_canary(
    caplog: pytest.LogCaptureFixture,
) -> None:
    _debug_everywhere(caplog)
    bad = ofx_file(TXNS).replace(b"<DTPOSTED>20260301", b"<DTPOSTED>2026XX01")
    with pytest.raises(ParseError):
        parse_ofx(bad)
    assert not [f for f in _FORMS if f in caplog.text.upper()]


def test_ofx_without_fi_block_falls_back_to_generic_source() -> None:
    source, rows = parse_ofx(ofx_file(TXNS, org=None))
    assert source == "ofx"
    assert len(rows) == len(TXNS)
