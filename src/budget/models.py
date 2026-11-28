import datetime
from dataclasses import dataclass
from enum import StrEnum


class Category(StrEnum):
    GROCERIES = "Groceries"
    DINING = "Dining"
    TRANSIT = "Transit"
    CAR_GAS = "Car/Gas"
    SHOPPING = "Shopping"
    ENTERTAINMENT = "Entertainment"
    SUBSCRIPTIONS = "Subscriptions"
    BILLS = "Bills"
    TRAVEL = "Travel"
    HEALTH = "Health"
    TRANSFERS = "Transfers"
    CARD_PAYMENT = "Card payment"
    UNCATEGORIZED = "Uncategorized"


SPENDING_EXCLUDED: frozenset[Category] = frozenset(
    {Category.TRANSFERS, Category.CARD_PAYMENT}
)


@dataclass(frozen=True, slots=True)
class RawRow:
    """Parser output: the ONLY fields allowed out of a statement."""

    row_number: int  # 1-based data row in the source file
    date: datetime.date
    description: str  # unscrubbed; never persisted
    amount_cents: int  # positive = spent
    bank_category: str | None


@dataclass(frozen=True, slots=True)
class CleanTxn:
    id: str
    source: str  # profile name: "amex_ca" | "rogers" | "ofx"
    date: datetime.date
    description: str  # scrubbed
    merchant: str  # merchant_key(description)
    amount_cents: int
    category: Category
