import json
import os
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from budget.categorize.defaults import BANK_CATEGORY_MAP, DEFAULT_RULES
from budget.categorize.rules import categorize, load_user_rules, save_user_rule
from budget.models import Category as C

DEFAULT_CASES: dict[C, list[str]] = {
    C.TRANSFERS: ["E-TRANSFER [PERSON]", "E-TRANSFER [PERSON] 12"],
    C.CARD_PAYMENT: [
        "PAYMENT RECEIVED - THANK YOU",
        "THANK YOU FOR YOUR PAYMENT",
        "PAIEMENT RECU MERCI",
        "PAYMENT RECEIVED",
        "PAYMENT 12345",
        "ROGERS BANK PAYMENT",
    ],
    C.GROCERIES: [
        "LOBLAWS #1234",
        "NO FRILLS 456",
        "METRO 123 MONTREAL",
        "SOBEYS 99",
        "FRESHCO 12",
        "FOOD BASICS 5",
        "FARM BOY 77",
        "WHOLE FOODS MARKET",
        "T&T SUPERMARKET",
        "REAL CDN SUPERSTORE",
        "ZEHRS 4",
        "FORTINOS 8",
        "VALU-MART 3",
        "COSTCO WHOLESALE",
        "INSTACART*ORDER",
        "LONGO'S 12",
        "SAVE-ON-FOODS 12",
        "SAVE ON FOODS 12",
        "SAFEWAY 4",
        "IGA EXTRA 9",
        "PROVIGO 3",
        "MAXI 7",
        "SUPER C 2",
        "FOODLAND 1",
        "H MART",
        "CORNER GROCERY",
        "ASIAN SUPERMARKET",
    ],
    C.DINING: [
        "UBER EATS TORONTO",
        "UBER* EATS",
        "UBER *EATS TORONTO",
        "UBEREATS",
        "DOORDASH*ORDER",
        "SKIP THE DISHES",
        "SKIPTHEDISHES",
        "TIM HORTONS 1234",
        "STARBUCKS 123",
        "MCDONALD'S 5",
        "A&W 22",
        "SUBWAY 4455",
        "PIZZA PIZZA",
        "JOES RESTAURANT",
        "BLUE CAFE",
        "COFFEE TIME",
        "SUSHI BAR",
        "BURGER KING",
        "CHIPOTLE 12",
        "POPEYES 3",
        "WENDY'S 8",
        "KFC 55",
        "HARVEY'S 9",
        "DOMINO'S 12",
        "PIZZA HUT 3",
        "DAIRY QUEEN 8",
        "SECOND CUP 2",
        "TACO BELL 5",
        "FIVE GUYS 4",
        "SWISS CHALET 6",
        "LOCAL BISTRO",
        "THE GRILL HOUSE",
        "IRISH PUB",
        "FANTUAN ORDER",
    ],
    C.TRANSIT: [
        "UBER TRIP",
        "UBER* TRIP",
        "UBER* TRIP HELP.UBER.COM",
        "LYFT RIDE",
        "PRESTO FARE",
        "TTC 123",
        "GO TRANSIT",
        "VIA RAIL 9",
        "OC TRANSPO",
        "TRANSLINK 12",
        "COMPASS VENDING",
    ],
    C.CAR_GAS: [
        "PETRO-CANADA 5678",
        "PETRO CANADA 1",
        "ESSO 33",
        "SHELL C12345",
        "PIONEER 7",
        "ULTRAMAR 4",
        "HUSKY 2",
        "CANADIAN TIRE GAS BAR",
        "COSTCO GAS #535",
        "COSTCO* GAS",
        "GAS BAR 4",
        "PARKING LOT 5",
        "IMPARK 8",
        "GREEN P 12",
        "407 ETR 123",
    ],
    C.SUBSCRIPTIONS: [
        "NETFLIX.COM",
        "SPOTIFY P1",
        "DISNEY PLUS",
        "DISNEYPLUS",
        "CRAVE 12",
        "APPLE.COM/BILL",
        "APPLE COM BILL",
        "YOUTUBE PREMIUM",
        "AMAZON PRIME",
        "PRIME VIDEO",
        "AUDIBLE 1",
        "PATREON 4",
        "ADOBE 5",
        "ICLOUD 9",
        "CLAUDE.AI SUBSCRIPTION",
        "CLAUDE AI",
        "ANTHROPIC",
        "OPENAI *CHATGPT SUBSCR",
        "GOOGLE *ONE",
        "GOOGLE STORAGE",
        "GOOGLE *WORKSPACE",
        "GITHUB INC",
        "DROPBOX",
    ],
    C.HEALTH: [
        "SHOPPERS DRUG MART",
        "REXALL 12",
        "MAIN PHARMACY",
        "PHARMA PLUS",
        "LONDON DRUGS",
        "DENTAL CARE",
        "WALK-IN CLINIC",
        "PHYSIO PLUS",
        "OPTOMETRIST",
        "OPTOMETRY CLINIC",
    ],
    C.SHOPPING: [
        "AMAZON.CA",
        "AMZN MKTP",
        "WALMART 12",
        "CANADIAN TIRE 5",
        "BEST BUY 3",
        "IKEA 77",
        "WINNERS 8",
        "HOMESENSE 4",
        "DOLLARAMA 12",
        "HOME DEPOT 9",
        "STAPLES 3",
        "SEPHORA 2",
        "UNIQLO 1",
        "H&M 12",
        "ZARA 5",
        "ETSY.COM",
        "EBAY O*12",
    ],
    C.ENTERTAINMENT: [
        "CINEPLEX 12",
        "TICKETMASTER",
        "STEAM PURCHASE",
        "PLAYSTATION NETWORK",
        "XBOX GAME",
        "NINTENDO 4",
        "EVENTBRITE",
    ],
    C.BILLS: [
        "ROGERS 12",
        "BELL CANADA",
        "BELL MOBILITY",
        "TELUS 5",
        "FIDO 2",
        "KOODO 3",
        "VIRGIN PLUS",
        "FREEDOM MOBILE",
        "HYDRO ONE",
        "ENBRIDGE GAS",
        "TD INSURANCE",
    ],
    C.TRAVEL: [
        "AIR CANADA 123",
        "WESTJET 4",
        "PORTER AIRLINES",
        "FLAIR AIR",
        "EXPEDIA",
        "AIRBNB",
        "BOOKING.COM",
        "HOTEL ABC",
        "MARRIOTT 1",
        "HILTON 3",
    ],
    C.UNCATEGORIZED: ["SOME RANDOM SHOP", "UNKNOWN", ""],
}
CASES = [(d, c) for c, ds in DEFAULT_CASES.items() for d in ds]

NEGATIVES = [
    "METROLINX",
    "SHELLS AND CO",
    "SUBWAYS",
    "COMPASSION CLINICS",
    "ESSOS",
    "PRESSO",
    "CRAVEN",
    "HYDROPONICS",
    "PORTERHOUSE",
    "STEAMBOAT",
    "ZARAH",
    "BATTC",
    "PARKINGSON",
    "FLAIRS",
    "AIRBNBX",
    "COSTCOS",
    "TTCX",
    "ROGERSON",
    "BELLA",
    "PUBLIX",
    "MAXIMUM",
    "DOMINOS PLAZA",
    "GRILLS",
    "GOOGLES",
    "BIGA",
]


def test_default_cases_size() -> None:
    assert len(CASES) >= 80


@pytest.mark.parametrize(("desc", "cat"), CASES)
def test_default_rules_table(desc: str, cat: C) -> None:
    assert categorize(desc, "X", None, {}) == cat


@pytest.mark.parametrize("desc", NEGATIVES)
def test_keyword_needs_word_boundary(desc: str) -> None:
    assert categorize(desc, "X", None, {}) == C.UNCATEGORIZED


def test_digits_adjacent_still_match() -> None:
    assert categorize("SHELL12345", "X", None, {}) == C.CAR_GAS


def test_default_rule_shape() -> None:
    assert all(isinstance(c, C) for _, c in DEFAULT_RULES)


def test_user_rule_beats_default() -> None:
    rules = {"COSTCO WHOLESALE": C.SHOPPING}
    assert categorize("COSTCO WHOLESALE #5", "COSTCO WHOLESALE", None, rules) == (
        C.SHOPPING
    )
    assert categorize("COSTCO WHOLESALE #5", "COSTCO", None, rules) == C.GROCERIES


def test_default_beats_bank_category() -> None:
    assert categorize("LOBLAWS", "LOBLAWS", "Restaurant", {}) == C.GROCERIES


@pytest.mark.parametrize(("kw", "cat"), BANK_CATEGORY_MAP)
def test_bank_category_fallback(kw: str, cat: C) -> None:
    assert categorize("ZZZ", "ZZZ", f"Foo {kw.upper()} Bar", {}) == cat


def test_bank_category_map_covers_spec() -> None:
    assert {c for _, c in BANK_CATEGORY_MAP} == {
        C.GROCERIES,
        C.DINING,
        C.TRANSIT,
        C.CAR_GAS,
        C.TRAVEL,
        C.HEALTH,
        C.BILLS,
        C.ENTERTAINMENT,
    }


def test_bank_category_unknown_string() -> None:
    assert categorize("ZZZ", "ZZZ", "Mystery", {}) == C.UNCATEGORIZED
    assert categorize("ZZZ", "ZZZ", None, {}) == C.UNCATEGORIZED


def test_save_then_load_roundtrip(tmp_rules_path: Path) -> None:
    save_user_rule(tmp_rules_path, "B", C.DINING)
    save_user_rule(tmp_rules_path, "A", C.BILLS)
    save_user_rule(tmp_rules_path, "B", C.TRAVEL)
    assert load_user_rules(tmp_rules_path) == {"A": C.BILLS, "B": C.TRAVEL}
    assert tmp_rules_path.read_text() == ('{\n  "A": "Bills",\n  "B": "Travel"\n}')
    assert tmp_rules_path.stat().st_mode & 0o777 == 0o600
    assert [p.name for p in tmp_rules_path.parent.iterdir()] == ["rules.json"]


def test_load_missing_file_empty(tmp_rules_path: Path) -> None:
    assert load_user_rules(tmp_rules_path) == {}


@pytest.mark.parametrize(
    "text",
    ["{not json", '{"A": "Nope"}', '{"A": 5}', '{"A": ["x"]}', "[1]", "null", "\xff"],
)
def test_load_invalid_raises(tmp_rules_path: Path, text: str) -> None:
    tmp_rules_path.parent.mkdir(parents=True)
    tmp_rules_path.write_bytes(text.encode("latin-1"))
    with pytest.raises(ValueError, match=r"^invalid rules file$") as ei:
        load_user_rules(tmp_rules_path)
    assert ei.value.__cause__ is None
    assert ei.value.__suppress_context__ is False
    assert ei.value.__context__ is None


def test_save_is_atomic(tmp_rules_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    save_user_rule(tmp_rules_path, "A", C.BILLS)
    before = tmp_rules_path.read_text()

    def boom(*_: object) -> None:
        raise OSError("boom")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError, match="boom"):
        save_user_rule(tmp_rules_path, "B", C.DINING)
    assert tmp_rules_path.read_text() == before
    assert json.loads(before) == {"A": "Bills"}
    assert [p.name for p in tmp_rules_path.parent.iterdir()] == ["rules.json"]


@given(st.text(), st.text(), st.one_of(st.none(), st.text()))
def test_categorize_total(desc: str, merchant: str, bank: str | None) -> None:
    assert isinstance(categorize(desc, merchant, bank, {}), C)


def test_costco_gas_vs_groceries() -> None:
    assert categorize("COSTCO GAS #535", "X", None, {}) == C.CAR_GAS
    assert categorize("COSTCO WHOLESALE #535", "X", None, {}) == C.GROCERIES
    assert categorize("COSTCO GASTRO", "X", None, {}) == C.GROCERIES


def test_bank_category_word_start() -> None:
    assert categorize("ZZZ", "ZZZ", "Heating & Plumbing", {}) == C.UNCATEGORIZED
    assert categorize("ZZZ", "ZZZ", "Fast Food", {}) == C.DINING


def test_bank_category_utilities_before_gas() -> None:
    assert categorize("ZZZ", "ZZZ", "Utilities - Natural Gas", {}) == C.BILLS
    assert categorize("ZZZ", "ZZZ", "Gas Stations", {}) == C.CAR_GAS


def test_save_user_rule_creates_missing_parent_dirs(tmp_path: Path) -> None:
    path = tmp_path / "a" / "b" / "rules.json"
    save_user_rule(path, "A", C.BILLS)
    assert load_user_rules(path) == {"A": C.BILLS}


def test_save_user_rule_writes_temp_file_next_to_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Same-directory temp file keeps os.replace atomic (no cross-device rename).
    sources: list[Path] = []
    real = os.replace

    def spy(src: str, dst: str) -> None:
        sources.append(Path(src))
        real(src, dst)

    monkeypatch.setattr(os, "replace", spy)
    path = tmp_path / "data" / "rules.json"
    save_user_rule(path, "A", C.BILLS)
    [src] = sources
    assert src.parent == path.parent
    assert src.name.startswith(".rules-")


@pytest.mark.parametrize(
    ("desc", "cat"),
    [
        ("ROGERS WIRELESS", C.BILLS),
        ("ROGERS 123", C.BILLS),
        ("PAYPAL *SOMETHING", C.UNCATEGORIZED),
        ("MY PAYMENTS INC", C.UNCATEGORIZED),
    ],
)
def test_card_payment_rule_not_too_wide(desc: str, cat: C) -> None:
    assert categorize(desc, desc, None, {}) == cat
