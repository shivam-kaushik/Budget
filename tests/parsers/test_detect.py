from datetime import date

import pytest
from factories import CANARIES, FakeTxn, amex_csv, ofx_file, rogers_csv
from hypothesis import given
from hypothesis import strategies as st

import budget.parsers.detect
from budget.parsers.detect import parse_any
from budget.parsers.errors import ParseError, UnknownFormatError
from budget.parsers.profiles import Profile, load_profiles, profile_from_toml

TXNS = [FakeTxn(date(2026, 3, 1), "COFFEE", 450, None)]
MSG = "unrecognized statement format; expected one of: amex_ca, rogers, ofx, pdf"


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


def _profile(skip: int, encoding: str = "utf-8") -> Profile:
    return profile_from_toml(
        f'name = "custom"\nencoding = "{encoding}"\nskip_lines = {skip}\n'
        'date_column = "D"\ndate_format = "%Y-%m-%d"\ndescription_column = "De"\n'
        'amount_column = "A"\ncharge_sign = 1\nskip_statuses = []\n'
    )


def test_detect_skips_preamble_and_matches_exact_header() -> None:
    data = b"Statement for card\nas of today\nD,De,A\n2026-03-01,COFFEE,4.50\n"
    source, rows, _ = parse_any(data, [_profile(2)])
    assert (source, [r.amount_cents for r in rows]) == ("custom", [450])
    with pytest.raises(UnknownFormatError):
        parse_any(data, [_profile(0)])


def test_detect_undecodable_is_no_match() -> None:
    with pytest.raises(UnknownFormatError, match=f"^{MSG}$"):
        parse_any(b"D,De,A\n2026-03-01,\xff,1.00\n", [_profile(0)])


def test_detect_ofx_header_only_in_first_512_bytes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(budget.parsers.detect, "parse_ofx", lambda d: ("ofx", []))
    assert parse_any(b"OFXHEADER:100\n" + b" " * 600 + b"<OFX>", [])[0] == "ofx"
    late = b" " * 504 + b"OFXHEADER"
    with pytest.raises(UnknownFormatError):
        parse_any(late, [])


def test_padded_headers_end_to_end() -> None:
    data = amex_csv(TXNS, inject_canaries=False).decode("utf-8-sig")
    head, rest = data.split("\r\n", 1) if "\r\n" in data else data.split("\n", 1)
    padded = ", ".join(f" {c} " for c in head.split(",")) + "\n" + rest
    source, rows, _ = parse_any(padded.encode(), load_profiles())
    assert (source, rows[0].description) == ("amex_ca", "COFFEE")
