import random

import pytest
from factories import luhn_card
from hypothesis import given
from hypothesis import strategies as st

from budget.privacy.guard import (
    CARD_RE,
    DIGITS_RE,
    EMAIL_RE,
    PHONE_RE,
    POSTAL_RE,
    PiiHit,
    PiiLeakError,
    card_spans,
    find_pii,
    luhn_valid,
    name_re,
)

VALID_PANS = [
    "4111111111111111",
    "4012888888881881",
    "4222222222222",
    "5555555555554444",
    "5105105105105100",
    "378282246310005",
    "371449635398431",
    "6011111111111117",
    "30569309025904",
    "3530111333300000",
]


def _bump(pan: str) -> str:
    return pan[:-1] + str((int(pan[-1]) + 1) % 10)


@pytest.mark.parametrize("pan", VALID_PANS)
def test_luhn_known_valid(pan: str) -> None:
    assert luhn_valid(pan)


@pytest.mark.parametrize("pan", VALID_PANS)
def test_luhn_known_invalid(pan: str) -> None:
    assert not luhn_valid(_bump(pan))


def test_luhn_length_bounds() -> None:
    assert not luhn_valid("0" * 12)
    assert not luhn_valid("0" * 20)


@given(st.integers(0, 2**32), st.integers(13, 19), st.data())
def test_luhn_property(seed: int, n: int, data: st.DataObject) -> None:
    card = luhn_card(random.Random(seed), n)  # noqa: S311
    assert luhn_valid(card)
    i = data.draw(st.integers(0, n - 1))
    d = data.draw(st.integers(1, 9))
    bad = card[:i] + str((int(card[i]) + d) % 10) + card[i + 1 :]
    assert not luhn_valid(bad)


def _spaced(p: str) -> str:
    return " ".join(p[i : i + 4] for i in range(0, len(p), 4))


def _dashed(p: str) -> str:
    return "-".join(p[i : i + 4] for i in range(0, len(p), 4))


DETECT = (
    [(f"PURCHASE {_spaced(p)}", ["card"]) for p in VALID_PANS]
    + [(f"PURCHASE {_dashed(p)}", ["card"]) for p in VALID_PANS]
    + [(f"CARD {p}", ["card", "digits"]) for p in VALID_PANS]
    + [
        ("4539 1488 0343 6467", ["card"]),
        ("x@y.ca", ["email"]),
        ("PAY john.doe@example.com NOW", ["email"]),
        ("(416) 555-0199", ["phone"]),
        ("+1 416 555 0199", ["phone"]),
        ("416-555-0199", ["phone"]),
        ("416.555.0199", ["phone"]),
        ("1-416-555-0199", ["phone"]),
        ("TEL 1 (416) 555 0199", ["phone"]),
        ("m5v3l9", ["postal"]),
        ("M5V 3L9", ["postal"]),
        ("SHIP k1a-0b1", ["postal"]),
        ("4111 1111 1111 1111 12", ["card"]),
        ("12 4111 1111 1111 1111", ["card"]),
        ("2024 4111-1111-1111-1111", ["card"]),
        ("4111 1111 1111 1111 1", ["card"]),
        ("4111 1111 1111 1111 1 2 3", ["card"]),
        ("4111.1111.1111.1111", ["card"]),
        ("4111  1111  1111  1111", ["card"]),
        ("4111\t1111\t1111\t1111", ["card"]),
        ("CARD 4111/1111/1111/1111", ["card"]),
        ("CARD 4111_1111_1111_1111", ["card"]),
        ("CARD 4111,1111,1111,1111", ["card"]),
        ("CARD 4111/1111-1111_1111", ["card"]),
        ("PRESTO ETIK 2024 11 05", []),
        ("TIM HORTONS #1234", []),
        ("COSTCO WHOLESALE #535", []),
        ("123456", ["digits"]),
        ("REF 8800112233", ["digits", "phone"]),
        ("1234567890123", ["digits"]),
        ("4111111111111112", ["digits"]),
        ("TO a@b.co 416-555-0199", ["email", "phone"]),
        ("M5V 3L9 REF 123456", ["digits", "postal"]),
    ]
)


@pytest.mark.parametrize(("text", "kinds"), DETECT)
def test_find_pii_detects(text: str, kinds: list[str]) -> None:
    assert [h.kind for h in find_pii(text, [])] == kinds


def test_card_spans_exact() -> None:
    t = "A 12 4111 1111 1111 1111 B"
    assert [t[a:b] for a, b in card_spans(t)] == ["4111 1111 1111 1111"]


@pytest.mark.parametrize(
    "text", ["SHIVAM  KAUSHIK", "Shivam-Kaushik", "x shivam.kaushik"]
)
def test_name_flexible_separators(text: str) -> None:
    assert find_pii(text, ["Shivam Kaushik"]) == [PiiHit("name")]


def test_name_ending_in_dot() -> None:
    assert find_pii("PAY J. DOE.", ["J. Doe."]) == [PiiHit("name")]


@given(
    st.integers(0, 2**32),
    st.integers(13, 19),
    st.lists(st.sampled_from([" ", "-", ".", "  ", "\t"]), min_size=19, max_size=19),
    st.lists(st.integers(1, 5).map(lambda n: "7" * n), max_size=2),
    st.lists(st.integers(1, 5).map(lambda n: "3" * n), max_size=2),
    st.integers(1, 6),
)
def test_card_with_adjacent_digits_property(
    seed: int, n: int, seps: list[str], pre: list[str], post: list[str], size: int
) -> None:
    card = luhn_card(random.Random(seed), n)  # noqa: S311
    chunks = [card[i : i + size] for i in range(0, n, size)]
    body = "".join(c + seps[i] for i, c in enumerate(chunks[:-1])) + chunks[-1]
    text = " ".join([*pre, body, *post])
    assert "card" in [h.kind for h in find_pii(text, [])]


def test_find_pii_name_case_folded() -> None:
    assert find_pii("GROSS MARKT", ["Groß"]) == [PiiHit("name")]


def test_find_pii_name_mixed_case() -> None:
    assert find_pii("Pay ShIvAm KaUsHiK now", ["shivam kaushik"]) == [PiiHit("name")]


CLEAN = [
    "COSTCO WHOLESALE #535",
    "UBER* EATS",
    "AMAZON.CA [CARD]",
    "TIM HORTONS 1234",
    "PRESTO ETIK",
    "E-TRANSFER [PERSON]",
    "INTERAC E-TRANSFER TO [PERSON] [EMAIL] [PHONE]",
    "SHIPPING TO [POSTAL]",
    "ORDER [NUM]",
    "LOBLAWS #1234",
    "SHOPPERS DRUG MART 1021",
    "NETFLIX.COM",
    "SPOTIFY P1A2",
    "WALMART SUPERCENTER #3045",
    "STARBUCKS STORE 12345",
    "PETRO-CANADA 4567",
    "SHELL C12345",
    "MCDONALD'S #1234",
    "A&W 0123",
    "LCBO/RAO #0456",
    "METRO #9876",
    "ROGERS WIRELESS",
    "BELL MOBILITY",
    "HYDRO ONE",
    "TD CANADA TRUST PAYMENT",
    "PAYMENT THANK YOU",
    "GOOGLE *YOUTUBE",
    "APPLE.COM/BILL",
    "AIR CANADA 014",
    "VIA RAIL 2024",
    "TTC FARE",
    "DOLLARAMA #0789",
    "IKEA NORTH YORK",
    "HOME DEPOT #7123",
    "CANADIAN TIRE #123",
    "SUBWAY 45678",
    "PIZZA PIZZA 1-800",
    "UBER   *TRIP",
    "PAYPAL *STEAM",
    "FREEDOM MOBILE",
    "SQ *COFFEE SHOP",
    "TST* BAR 2024-05",
    "",
    "   ",
    "ONTARIO 511",
    "AMZN MKTP CA 1A2B3C",
    "REFUND 12 34 56",
    "ITEM 416 555",
]


@pytest.mark.parametrize("text", CLEAN)
def test_find_pii_clean(text: str) -> None:
    assert find_pii(text, ["Shivam Kaushik", "K"]) == []


def test_guard_flags_owner_name_case_insensitive() -> None:
    names = ["Shivam Kaushik"]
    assert find_pii("PAYPAL *SHIVAM KAUSHIK", names) == [PiiHit("name")]
    assert find_pii("PAYPAL *SHIVAMX", names) == []


def test_short_names_ignored() -> None:
    assert find_pii("KFC", ["K"]) == []


def test_pii_leak_error_message_has_no_value() -> None:
    e = PiiLeakError(7, ["phone", "card"])
    assert str(e) == "PII detected in row 7: card, phone"
    assert [c for c in str(e) if c.isdigit()] == ["7"]


def test_exported_patterns_and_name_re() -> None:
    for p in (CARD_RE, DIGITS_RE, EMAIL_RE, PHONE_RE, POSTAL_RE):
        assert p.pattern
    assert name_re("a.b").search("X A.B Y")
    assert not name_re("a.b").search("AXB")


@given(st.text())
def test_find_pii_never_raises(text: str) -> None:
    assert isinstance(find_pii(text, ["Shivam"]), list)


def test_two_letter_name_is_detected() -> None:
    assert find_pii("PAY JO NOW", ["Jo"]) == [PiiHit("name")]


def test_card_spans_nineteen_digit_card() -> None:
    card = luhn_card(random.Random(7), 19)  # noqa: S311
    assert card_spans(f"X {card} Y") == [(2, 21)]
