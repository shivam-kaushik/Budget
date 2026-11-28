import csv
import datetime
import io
import random

from factories import (
    AMEX_HEADER,
    CANARIES,
    ROGERS_HEADER,
    FakeTxn,
    amex_csv,
    fake_txns,
    luhn_card,
    ofx_file,
    rogers_csv,
)
from hypothesis import given
from ofxtools.Parser import OFXTree


def _luhn_ok(num: str) -> bool:
    digits = [int(c) for c in num if c.isdigit()]
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


ROWS = [
    FakeTxn(datetime.date(2026, 3, 5), "COFFEE SHOP", 1234, "Restaurants"),
    FakeTxn(datetime.date(2026, 3, 6), "REFUND STORE", -1200, None),
]


def test_luhn_card_valid_1000_seeds() -> None:
    for seed in range(1000):
        card = luhn_card(random.Random(seed))  # noqa: S311
        assert len(card) == 16
        assert _luhn_ok(card)


def test_canary_card_is_luhn_valid() -> None:
    assert _luhn_ok(CANARIES["card"])


def test_amex_csv_header_matches_profile_columns() -> None:
    raw = amex_csv(ROWS)
    assert raw.startswith(b"\xef\xbb\xbf")
    first = raw.decode("utf-8-sig").splitlines()[0]
    assert first == ",".join(AMEX_HEADER)
    assert {"Date", "Description", "Amount"} <= set(first.split(","))
    assert "05 Mar. 2026" in raw.decode("utf-8-sig")
    assert "-12.00" in raw.decode("utf-8-sig")


def test_rogers_csv_header_and_formats() -> None:
    text = rogers_csv(ROWS).decode()
    assert text.splitlines()[0] == ",".join(ROGERS_HEADER)
    assert "2026-03-05" in text
    assert "$12.34" in text
    assert "-$12.00" in text


def test_rogers_csv_has_pending_rows() -> None:
    text = rogers_csv(ROWS, pending=2).decode()
    assert text.count("PENDING") == 2
    assert text.count("APPROVED") == len(ROWS) + 1  # +1 injected P2P row


AMEX_WHITELIST = {"Date", "Date Processed", "Description", "Amount"}
ROGERS_WHITELIST = {
    "Date",
    "Posted Date",
    "Activity Type",
    "Activity Status",
    "Merchant Category Description",
    "Merchant Name",
    "Amount",
}


def test_every_canary_present_in_generated_csv() -> None:
    cases = [
        (amex_csv(ROWS).decode("utf-8-sig"), AMEX_WHITELIST),
        (rogers_csv(ROWS, pending=1).decode(), ROGERS_WHITELIST),
    ]
    for text, whitelist in cases:
        for key, value in CANARIES.items():
            assert value in text, key
        rows = list(csv.DictReader(io.StringIO(text)))
        assert rows
        for row in rows:
            for col, val in row.items():
                if col not in whitelist:
                    assert any(c in val for c in CANARIES.values()), col


def test_p2p_row_only_when_injected() -> None:
    for text in (
        amex_csv(ROWS).decode("utf-8-sig"),
        rogers_csv(ROWS).decode(),
    ):
        assert any(
            "E-TRANSFER" in r["Description" if "Description" in r else "Merchant Name"]
            and CANARIES["name"]
            in r["Description" if "Description" in r else "Merchant Name"]
            for r in csv.DictReader(io.StringIO(text))
        )
    for text in (
        amex_csv(ROWS, inject_canaries=False).decode("utf-8-sig"),
        rogers_csv(ROWS, inject_canaries=False).decode(),
    ):
        assert "E-TRANSFER" not in text


def test_no_canary_when_not_injected() -> None:
    for text in (
        amex_csv(ROWS, inject_canaries=False).decode("utf-8-sig"),
        rogers_csv(ROWS, inject_canaries=False, pending=1).decode(),
    ):
        for key, value in CANARIES.items():
            assert value not in text, key
        assert "QZXCANARY" not in text


def test_ofx_file_parses_with_ofxtools() -> None:
    raw = ofx_file(ROWS, org="ROGERS BANK")
    assert raw.startswith(b"OFXHEADER:100")
    tree = OFXTree()
    tree.parse(io.BytesIO(raw))
    ofx = tree.convert()
    stmt = ofx.statements[0]
    assert stmt.account.acctid == CANARIES["card"].replace(" ", "")
    amounts = [t.trnamt for t in stmt.transactions]
    assert [int(a * 100) for a in amounts] == [-1234, 1200]
    for t in stmt.transactions:
        assert CANARIES["name"] in t.memo
        assert t.fitid.startswith(CANARIES["ref"])
        assert len(t.name) <= 32


@given(fake_txns)
def test_fake_txns_strategy_shape(rows: list[FakeTxn]) -> None:
    assert len(rows) <= 30
    for r in rows:
        assert r.amount_cents != 0
        assert -50_000 <= r.amount_cents <= 500_000
        assert r.merchant.strip()
        assert len(r.merchant) <= 32
        assert not any(c.isdigit() for c in r.merchant)
        assert datetime.date(2024, 1, 1) <= r.date <= datetime.date(2026, 12, 31)
