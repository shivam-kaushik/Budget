import datetime as dt
import itertools

from budget.analytics import to_frame
from budget.insights import Insight, build_insights
from budget.models import Category, CleanTxn

_ids = itertools.count()


def tx(d: str, cents: int, merchant: str, cat: Category = Category.GROCERIES):
    return CleanTxn(
        f"id{next(_ids)}", "s", dt.date.fromisoformat(d), "desc", merchant, cents, cat
    )


def dining_spike():
    # prior 10000+29130+50000 = 89130 -> baseline 29710; current 41000 -> +38%
    D = Category.DINING
    return [
        tx("2026-01-10", 10000, "Old1", D),
        tx("2026-02-10", 29130, "Old2", D),
        tx("2026-03-10", 50000, "Old3", D),
        tx("2026-04-03", 24000, "Cafe", D),
        tx("2026-04-12", 9000, "Cafe", D),
        tx("2026-04-20", 8000, "Diner", D),
    ]


def recurring_txns():
    # monthly 1599 + weekly 1000*52/12 (4333.33) + yearly 12000/12 (1000) = 6932.33
    return [
        *(tx(d, 1599, "Netflix") for d in ("2026-01-05", "2026-02-05", "2026-03-05")),
        *(tx(d, 1000, "Gym") for d in ("2026-03-01", "2026-03-08", "2026-03-15")),
        *(tx(d, 12000, "Ins") for d in ("2024-03-01", "2025-03-01", "2026-03-01")),
    ]


RECURRING = "You have 3 recurring charges totalling $69.32/month."


def test_spike_copy_exact():
    got = build_insights(to_frame(dining_spike()), "2026-04")
    assert got[0] == Insight(
        "spike",
        "Dining is $410.00 this month, 38% above your 3-month average ($297.10).",
    )


def test_driver_copy_exact():
    got = build_insights(to_frame(dining_spike()), "2026-04")
    assert got[1] == Insight("driver", "Biggest driver: Cafe (2 charges, $330.00).")
    assert len(got) == 2


def test_recurring_copy_exact_and_monthly_equivalent():
    got = build_insights(to_frame(recurring_txns()), "2026-04")
    assert got == [Insight("recurring", RECURRING)]


def test_no_insights_on_flat_month():
    flat = [tx(f"2026-0{m}-10", 10000, f"Shop{m}") for m in (1, 2, 3, 4)]
    assert build_insights(to_frame(flat), "2026-04") == []


def test_empty_df():
    assert build_insights(to_frame([]), "2026-04") == []


def test_order_spike_then_driver_then_recurring():
    df = to_frame(dining_spike() + recurring_txns())
    got = build_insights(df, "2026-04")
    assert [i.kind for i in got] == ["spike", "driver", "recurring"]
    assert got[2].text == RECURRING


def test_recurring_total_half_cent_rounds_up():
    # yearly 6 cents -> exactly 0.5 cent/month -> $0.01
    txns = [tx(d, 6, "Dues") for d in ("2024-03-01", "2025-03-01", "2026-03-01")]
    got = build_insights(to_frame(txns), "2026-03")
    assert got[-1] == Insight(
        "recurring", "You have 1 recurring charges totalling $0.01/month."
    )
