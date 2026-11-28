from datetime import date

import pytest
from factories import CANARIES, FakeTxn, amex_csv, ofx_file, rogers_csv
from hypothesis import given
from hypothesis import strategies as st

from budget.parsers.detect import parse_any
from budget.parsers.errors import ParseError, UnknownFormatError
from budget.parsers.profiles import load_profiles

TXNS = [FakeTxn(date(2026, 3, 1), "COFFEE", 450, None)]
MSG = "unrecognized statement format; expected one of: amex_ca, rogers, ofx"


def test_detect_amex() -> None:
    source, rows, skipped = parse_any(amex_csv(TXNS), load_profiles())
    assert (source, len(rows) >= 1, skipped) == ("amex_ca", True, 0)


def test_detect_rogers() -> None:
    source, rows, skipped = parse_any(rogers_csv(TXNS, pending=2), load_profiles())
    assert (source, len(rows) >= 1, skipped) == ("rogers", True, 2)


def test_detect_ofx() -> None:
    source, rows, skipped = parse_any(ofx_file(TXNS), load_profiles())
    assert (source, len(rows), skipped) == ("rogers", 1, 0)


def test_detect_qfx_lowercase_tag() -> None:
    # routed to the OFX parser (ParseError), not reported as unknown format
    with pytest.raises(ParseError):
        parse_any(b"junk <ofx> junk", load_profiles())


def test_header_mismatch_raises_unknown_format() -> None:
    data = amex_csv(TXNS).replace(b"Amount", b"Amt")
    with pytest.raises(UnknownFormatError) as ei:
        parse_any(data, load_profiles())
    assert str(ei.value) == MSG
    assert not any(c in str(ei.value) + repr(ei.value) for c in CANARIES.values())


def test_empty_input_raises_unknown_format() -> None:
    with pytest.raises(UnknownFormatError):
        parse_any(b"", load_profiles())


@given(st.binary())
def test_binary_garbage_raises_unknown_format(data: bytes) -> None:
    head = data[:512].upper()
    if b"OFXHEADER" in head or b"<OFX>" in head:
        return
    with pytest.raises(UnknownFormatError) as ei:
        parse_any(data, load_profiles())
    assert ei.value.__context__ is None
    assert ei.value.__cause__ is None
