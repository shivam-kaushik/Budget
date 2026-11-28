from datetime import date

import pytest

from budget.ids import assign_ids, make_txn_id

BASE = ("amex_ca", date(2025, 3, 4), 1234, "COFFEE SHOP", 0)


def test_txn_id_stable() -> None:
    assert make_txn_id(*BASE) == make_txn_id(*BASE)
    assert make_txn_id(*BASE) == "d4ed32193c0de8d0061629441e5be725"


@pytest.mark.parametrize(
    "idx,value",
    [
        (0, "rogers"),
        (1, date(2025, 3, 5)),
        (2, 1235),
        (3, "COFFEE SHOP 2"),
        (4, 1),
    ],
)
def test_txn_id_changes_per_field(idx: int, value: object) -> None:
    args = list(BASE)
    args[idx] = value
    assert make_txn_id(*args) != make_txn_id(*BASE)  # type: ignore[arg-type]


def test_assign_ids_counts_per_identical_tuple() -> None:
    a = (date(2025, 1, 1), 100, "X")
    b = (date(2025, 1, 2), 100, "X")
    ids = assign_ids("s", [a, b, a])
    assert len(set(ids)) == 3
    assert ids[0] == make_txn_id("s", *a, 0)
    assert ids[2] == make_txn_id("s", *a, 1)
    assert ids[1] == make_txn_id("s", *b, 0)


def test_assign_ids_third_identical_row_gets_own_id() -> None:
    a = (date(2025, 1, 1), 100, "X")
    assert assign_ids("s", [a, a, a])[2] == make_txn_id("s", *a, 2)
