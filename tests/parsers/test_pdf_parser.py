import contextlib
import io
from datetime import date

import pytest
from factories import CANARIES, pdf_file
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from pypdf import PdfWriter

import budget.parsers.pdf_parser as mod
from budget.parsers.detect import parse_any
from budget.parsers.errors import ParseError, UnknownFormatError
from budget.parsers.pdf_parser import parse_pdf
from budget.parsers.profiles import load_profiles

HEADER = [
    f"CARDMEMBER {CANARIES['name']}",
    f"Account {CANARIES['card']}",
    f"{CANARIES['address']} TORONTO {CANARIES['postal']}",
    "Statement period Jan 1, 2026 to Jan 31, 2026",
    "Transactions",
]


def rows(lines: list[str]):
    return parse_pdf(pdf_file([HEADER + lines]))


def test_two_dates_amex_style() -> None:
    r = rows(["05 Jan. 2026 06 Jan. 2026 TIM HORTONS #1234 TORONTO ON 4.50"])
    assert [(x.row_number, x.date, x.description, x.amount_cents) for x in r] == [
        (1, date(2026, 1, 5), "TIM HORTONS #1234 TORONTO ON", 450)
    ]
    assert r[0].bank_category is None


def test_month_day_comma_year_and_thousands() -> None:
    r = rows(["Jan 7, 2026 RENT PAYMENT $1,234.56"])
    assert (r[0].date, r[0].amount_cents) == (date(2026, 1, 7), 123456)


def test_iso_date() -> None:
    assert rows(["2026-01-09 UBER TRIP 12.00"])[0].date == date(2026, 1, 9)


@pytest.mark.parametrize("amt", ["-$20.00", "20.00 CR", "(20.00)"])
def test_credits_are_negative(amt: str) -> None:
    assert rows([f"Jan 10, 2026 REFUND SHOP {amt}"])[0].amount_cents == -2000


def test_year_inferred_from_statement_text() -> None:
    assert rows(["Jan 12 COFFEE SHOP 3.00"])[0].date == date(2026, 1, 12)


def test_year_inferred_across_december_january() -> None:
    pdf = pdf_file(
        [
            [
                "Statement Dec 15, 2025 - Jan 14, 2026",
                "Dec 20 GIFT 9.00",
                "Jan 3 FOOD 8.00",
            ]
        ]
    )
    assert [x.date for x in parse_pdf(pdf)] == [date(2025, 12, 20), date(2026, 1, 3)]


def test_full_month_names() -> None:
    assert rows(["January 5, 2026 SHOP 1.00", "5 September 2026 SHOP 2.00"])[
        1
    ].date == date(2026, 9, 5)


def test_no_year_anywhere_is_error() -> None:
    with pytest.raises(UnknownFormatError, match="has no year"):
        parse_pdf(pdf_file([["Jan 12 COFFEE SHOP 3.00"]]))


def test_latest_year_wins_over_stray_years() -> None:
    pdf = pdf_file(
        [["Rates since 2019 and 2024", "Statement Jan 14, 2026", "Jan 3 FOOD 8.00"]]
    )
    assert parse_pdf(pdf)[0].date == date(2026, 1, 3)


def test_amounts_are_not_years() -> None:
    pdf = pdf_file(
        [
            [
                "Statement Jan 14, 2026",
                "Credit limit $2,030.00 2031.50 2032,50",
                "Jan 3 FOOD 8.00",
            ]
        ]
    )
    assert parse_pdf(pdf)[0].date == date(2026, 1, 3)


def test_impossible_date_is_error() -> None:
    with pytest.raises(ParseError) as ei:
        rows(["Feb 30, 2026 SHOP 1.00"])
    assert str(ei.value) == "could not parse date in row 1"


def test_bad_amount_is_error() -> None:
    # two minus marks pass the line regex but not parse_amount
    with pytest.raises(ParseError) as ei:
        rows(["Jan 5, 2026 SHOP -(1.00)"])
    assert str(ei.value) == "could not parse amount in row 1"


def test_non_transaction_lines_are_dropped() -> None:
    r = rows(
        ["Jan 5, 2026 SHOP 1.00", "Total new balance 1.00", "Jan 6, 2026 no amount"]
    )
    assert len(r) == 1
    blob = " ".join(x.description for x in r)
    assert not any(v in blob for v in CANARIES.values())


def test_multi_page() -> None:
    pdf = pdf_file([["Jan 5, 2026 A 1.00"], ["Jan 6, 2026 B 2.00"]])
    assert [x.description for x in parse_pdf(pdf)] == ["A", "B"]


def test_no_transactions() -> None:
    with pytest.raises(UnknownFormatError, match="no transactions found in PDF"):
        parse_pdf(pdf_file([HEADER]))


def test_layout_mode_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake(_reader: object, mode: str) -> list[str]:
        return [] if mode == "plain" else ["JAN 5, 2026 SHOP 1.00"]

    monkeypatch.setattr(mod, "_extract", fake)
    assert len(parse_pdf(pdf_file([["x"]]))) == 1


def test_garbage_is_unreadable_without_chained_cause() -> None:
    with pytest.raises(UnknownFormatError, match="could not read PDF") as ei:
        parse_pdf(b"%PDF-1.4 " + CANARIES["card"].encode())
    assert ei.value.__context__ is None
    assert CANARIES["card"] not in str(ei.value)


def test_encrypted_is_rejected() -> None:
    w = PdfWriter()
    w.add_blank_page(100, 100)
    w.encrypt("secret")
    buf = io.BytesIO()
    w.write(buf)
    with pytest.raises(UnknownFormatError, match="password-protected"):
        parse_pdf(buf.getvalue())


def test_pypdf_logger_silenced() -> None:
    import logging

    parse_pdf(pdf_file([["Jan 5, 2026 A 1.00"]]))
    assert logging.getLogger("pypdf").level > logging.CRITICAL


def test_detect_routes_pdf() -> None:
    source, r, skipped = parse_any(pdf_file([["Jan 5, 2026 A 1.00"]]), load_profiles())
    assert (source, len(r), skipped) == ("pdf", 1, 0)


@settings(max_examples=40, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    st.lists(
        st.text(st.characters(min_codepoint=32, max_codepoint=126), max_size=60),
        max_size=8,
    )
)
def test_arbitrary_lines_never_raise_unexpected(lines: list[str]) -> None:
    with contextlib.suppress(ParseError, UnknownFormatError):
        parse_pdf(pdf_file([lines or ["x"]]))


def test_empty_password_encryption_is_readable() -> None:
    src = pdf_file([["Jan 5, 2026 A 1.00"]])
    from pypdf import PdfReader

    w = PdfWriter(clone_from=PdfReader(io.BytesIO(src)))
    w.encrypt("", owner_password="owner")  # noqa: S106
    buf = io.BytesIO()
    w.write(buf)
    assert len(parse_pdf(buf.getvalue())) == 1


def test_extraction_failure_is_fixed_message(monkeypatch: pytest.MonkeyPatch) -> None:
    from pypdf._page import PageObject

    def boom(self: object, *a: object, **k: object) -> str:
        raise RuntimeError(CANARIES["card"])

    monkeypatch.setattr(PageObject, "extract_text", boom)
    with pytest.raises(UnknownFormatError, match="could not read PDF") as ei:
        parse_pdf(pdf_file([["Jan 5, 2026 A 1.00"]]))
    assert ei.value.__context__ is None


def test_diagnose_reports_counts_and_masked_shapes() -> None:
    data = pdf_file(
        [
            [
                *HEADER,
                "Jan 5 Jan 6 COFFEE SHOP 4.50",
                "Jan 7 Jan 8 BOOKS 10.00",
                "Jan 9 Jan 10 LONG DESCRIPTION WRAPS",
                f"Jan 11 {CANARIES['name']} no amount here",
            ]
        ]
    )
    out = mod.diagnose_pdf(data)
    assert "rows parsed: 2" in out
    assert "dated lines not parsed: 2" in out
    assert "2026-01: 2" in out
    assert "years seen: 2026" in out
    assert "A 9 A 9 A A A" in out  # masked: letters -> A, digits -> 9, runs collapsed
    assert CANARIES["name"] not in out
    assert "COFFEE" not in out


def test_diagnose_unreadable_pdf_is_fixed_message() -> None:
    assert mod.diagnose_pdf(b"nope") == "could not read PDF"


def test_diagnose_survives_bad_dates_and_extract_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bad = pdf_file([["Feb 30 2026 SHOP 4.50", "2026"]])
    assert "rows parsed: 0" in mod.diagnose_pdf(bad)
    monkeypatch.setattr(mod, "_extract", lambda *_: None)
    assert mod.diagnose_pdf(bad) == "could not read PDF"


def test_july_to_august_statement_with_stray_prior_year_stays_in_latest_year() -> None:
    pdf = pdf_file(
        [
            [
                "Member since 2025",
                "Statement Jul 5 - Aug 4, 2026",
                "Jul 8 Jul 9 GROCER 12.00",
                "Aug 2 Aug 3 CAFE 4.00",
            ]
        ]
    )
    assert [x.date for x in parse_pdf(pdf)] == [date(2026, 7, 8), date(2026, 8, 2)]


def test_december_january_statement_naming_only_closing_year() -> None:
    pdf = pdf_file(
        [["Closing Jan 14, 2026", "Dec 20 Dec 21 GIFT 9.00", "Jan 3 Jan 4 FOOD 8.00"]]
    )
    assert [x.date for x in parse_pdf(pdf)] == [date(2025, 12, 20), date(2026, 1, 3)]


def test_future_years_in_text_are_not_the_statement_year(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _Today(date):
        @classmethod
        def today(cls) -> "_Today":
            return cls(2026, 11, 30)

    monkeypatch.setattr(mod, "date", _Today)
    pdf = pdf_file(
        [
            [
                "Card expires 12/2027 valid to 2027",
                "Statement Jul 5 - Aug 4, 2026",
                "Jul 8 Jul 9 GROCER 12.00",
            ]
        ]
    )
    assert parse_pdf(pdf)[0].date == date(2026, 7, 8)


def _freeze(monkeypatch: pytest.MonkeyPatch, y: int, m: int, d: int) -> None:
    class _Today(date):
        @classmethod
        def today(cls) -> "_Today":
            return cls(y, m, d)

    monkeypatch.setattr(mod, "date", _Today)


def test_yearless_december_is_not_in_the_future(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _freeze(monkeypatch, 2026, 11, 30)
    pdf = pdf_file(
        [
            [
                "Statement Dec 2025 due Jan 5, 2026",
                "Dec 20 Dec 21 GIFT 9.00",
                "Dec 22 FOOD 8.00",
            ]
        ]
    )
    assert [x.date for x in parse_pdf(pdf)] == [date(2025, 12, 20), date(2025, 12, 22)]


def test_explicit_future_year_is_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    _freeze(monkeypatch, 2026, 11, 30)
    assert rows(["Dec 20, 2026 GIFT 9.00"])[0].date == date(2026, 12, 20)


def test_leap_day_rolled_back_from_future_is_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _freeze(monkeypatch, 2026, 1, 15)
    pdf = pdf_file([["Statement Jan 2026", "Feb 29 SHOP 1.00"]])
    with pytest.raises(ParseError):
        parse_pdf(pdf)
