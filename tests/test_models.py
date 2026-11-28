import datetime
from dataclasses import FrozenInstanceError, fields

import pytest

from budget.models import SPENDING_EXCLUDED, Category, CleanTxn, RawRow


def test_rawrow_fields_are_whitelist() -> None:
    # P1 tripwire: adding a field to RawRow must fail here.
    assert {f.name for f in fields(RawRow)} == {
        "row_number",
        "date",
        "description",
        "amount_cents",
        "bank_category",
    }


def test_cleantxn_fields_exact() -> None:
    assert {f.name for f in fields(CleanTxn)} == {
        "id",
        "source",
        "date",
        "description",
        "merchant",
        "amount_cents",
        "category",
    }


def test_models_frozen() -> None:
    d = datetime.date(2026, 1, 2)
    raw = RawRow(1, d, "x", 100, None)
    clean = CleanTxn("i", "ofx", d, "x", "x", 100, Category.DINING)
    with pytest.raises(FrozenInstanceError):
        raw.amount_cents = 5  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        clean.category = Category.BILLS  # type: ignore[misc]


@pytest.mark.parametrize(
    ("member", "value"),
    [
        (Category.GROCERIES, "Groceries"),
        (Category.DINING, "Dining"),
        (Category.TRANSIT, "Transit"),
        (Category.CAR_GAS, "Car/Gas"),
        (Category.SHOPPING, "Shopping"),
        (Category.ENTERTAINMENT, "Entertainment"),
        (Category.SUBSCRIPTIONS, "Subscriptions"),
        (Category.BILLS, "Bills"),
        (Category.TRAVEL, "Travel"),
        (Category.HEALTH, "Health"),
        (Category.TRANSFERS, "Transfers"),
        (Category.CARD_PAYMENT, "Card payment"),
        (Category.UNCATEGORIZED, "Uncategorized"),
    ],
)
def test_category_values(member: Category, value: str) -> None:
    assert member == value
    assert len(Category) == 13


def test_spending_excluded_exact() -> None:
    assert {Category.TRANSFERS, Category.CARD_PAYMENT} == SPENDING_EXCLUDED
