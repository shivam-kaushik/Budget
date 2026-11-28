import pytest
from hypothesis import given
from hypothesis import strategies as st

from budget.money import AmountError, fmt_cents, parse_amount


@pytest.mark.parametrize(
    ("text", "cents"),
    [
        ("12.34", 1234),
        ("$1,234.56", 123456),
        (" -5.00 ", -500),
        ("(7.10)", -710),
        ("7.10 CR", -710),
        ("7.10CR", -710),
        ("7.10 cr", -710),
        ("0", 0),
        ("-0", 0),
        ("$0.5", 50),
        ("1,000", 100000),
        ("-$12.00", -1200),
        ("$-12.00", -1200),
        ("5", 500),
        ("5.", None),
        ("0.01", 1),
        ("0.00", 0),
        ("00.10", 10),
        ("999", 99900),
        ("999.99", 99999),
        ("1,000.00", 100000),
        ("12,345,678.90", 1234567890),
        ("$5", 500),
        ("$5.5", 550),
        ("-.5", None),
        ("(1,234.56)", -123456),
        ("($5.00)", -500),
        ("$1,234.56 CR", -123456),
        ("-1", -100),
        ("100", 10000),
        ("1234", 123400),
        ("1234.5", 123450),
        ("\t3.20\n", 320),
    ],
)
def test_parse_amount_table(text: str, cents: int | None) -> None:
    if cents is None:
        with pytest.raises(AmountError):
            parse_amount(text)
    else:
        assert parse_amount(text) == cents


@pytest.mark.parametrize(
    "text",
    [
        "",
        "abc",
        "1.234",
        "1..2",
        "--1",
        "(1",
        "1)",
        "1,23,4.5x",
        "1,23",
        ",100",
        "(-5)",
        "-5 CR",
        "(5) CR",
        "$$5",
        "12,34.00",
    ],
)
def test_parse_amount_rejects(text: str) -> None:
    with pytest.raises(AmountError) as exc:
        parse_amount(text)
    assert str(exc.value) == "invalid amount"
    if text:
        assert text not in str(exc.value)


@given(st.integers(-(10**9), 10**9))
def test_parse_amount_roundtrip(cents: int) -> None:
    assert parse_amount(fmt_cents(cents)) == cents


@pytest.mark.parametrize(
    ("cents", "text"),
    [(0, "$0.00"), (5, "$0.05"), (123456, "$1,234.56"), (-1200, "-$12.00")],
)
def test_fmt_cents_table(cents: int, text: str) -> None:
    assert fmt_cents(cents) == text


@pytest.mark.parametrize(
    "text",
    [
        "\u0661\u0662\u0663",
        "1\u0663.00",
        "\uff15",
        "1234567890123456",
        "1,234,567,890,123,456",
    ],
)
def test_parse_amount_rejects_non_ascii_and_overlong(text: str) -> None:
    with pytest.raises(AmountError):
        parse_amount(text)


def test_parse_amount_accepts_fifteen_integer_digits() -> None:
    assert parse_amount("123456789012345.67") == 12345678901234567
    assert parse_amount("999,999,999,999,999") == 99999999999999900
