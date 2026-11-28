import pytest
from hypothesis import given
from hypothesis import strategies as st

from budget.categorize.merchant import PROVINCES, merchant_key

CASES = [
    ("UBER* EATS", "UBER EATS"),
    ("UBER* TRIP HELP.UBER.COM", "UBER TRIP HELP.UBER.COM"),
    ("COSTCO WHOLESALE #535 TORONTO ON", "COSTCO WHOLESALE TORONTO"),
    ("AMAZON.CA [CARD]", "AMAZON.CA"),
    ("[NUM]", "UNKNOWN"),
    ("TIM HORTONS 1234", "TIM HORTONS"),
    ("", "UNKNOWN"),
    ("   ", "UNKNOWN"),
    ("ON", "UNKNOWN"),
    ("ON ON", "UNKNOWN"),
    ("123", "UNKNOWN"),
    ("#123", "UNKNOWN"),
    ("*", "UNKNOWN"),
    ("[CARD] [NUM]", "UNKNOWN"),
    ("E-TRANSFER [PERSON]", "E-TRANSFER"),
    ("LOBLAWS #1234 TORONTO ON", "LOBLAWS TORONTO"),
    ("NO FRILLS 456 OTTAWA ON", "NO FRILLS OTTAWA"),
    ("METRO 123 MONTREAL QC", "METRO MONTREAL"),
    ("SHELL C12345 CALGARY AB", "SHELL C12345 CALGARY"),
    ("PETRO-CANADA 5678 VANCOUVER BC", "PETRO-CANADA VANCOUVER"),
    ("STARBUCKS 12345 WINNIPEG MB", "STARBUCKS WINNIPEG"),
    ("SQ *COFFEE SHOP HALIFAX NS", "SQ COFFEE SHOP"),
    ("NETFLIX.COM", "NETFLIX.COM"),
    ("APPLE.COM/BILL ON", "APPLE.COM/BILL"),
    ("PAYMENT RECEIVED - THANK YOU", "PAYMENT RECEIVED -"),
    ("A B C D", "A B C"),
    ("A  B\tC", "A B C"),
    ("ON TARIO", "ON TARIO"),
    ("NSF FEE", "NSF FEE"),
    ("CAFE ON", "CAFE"),
    ("ON CAFE", "ON CAFE"),
    ("TORONTO ON ON", "TORONTO"),
    ("AB BC CD", "AB BC CD"),
    ("SHOP AB BC", "SHOP"),
    ("A B ON C", "A B"),
    ("5*", "UNKNOWN"),
    ("[[A][B]]", "[ ]"),
    ("SHOP #12 STORE 34 ST. JOHNS NL", "SHOP STORE ST."),
    ("TST* PIZZA 123 YT", "TST PIZZA"),
    ("WALMART #1234[CARD]", "WALMART"),
    ("7-ELEVEN 2345", "7-ELEVEN"),
    ("407 ETR 123456", "ETR"),
    ("H&M 0123 REGINA SK", "H&M REGINA"),
    ("PARKING 55 NT", "PARKING"),
    ("HOTEL 9 NU", "HOTEL"),
    ("BAR PE", "BAR"),
]
CASES += [(f"STORE 99 CITY {p}", "STORE CITY") for p in PROVINCES]
CASES += [(f"{p} STORE", f"{p} STORE") for p in PROVINCES]


def test_province_list() -> None:
    assert len(PROVINCES) == 13


@pytest.mark.parametrize(("desc", "key"), CASES)
def test_merchant_key_table(desc: str, key: str) -> None:
    assert merchant_key(desc) == key


def test_table_size() -> None:
    assert len(CASES) >= 60


@given(st.text())
def test_merchant_key_properties(s: str) -> None:
    k = merchant_key(s)
    assert k
    assert len(k.split()) <= 3
    assert merchant_key(k) == k
