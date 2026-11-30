"""Synthetic statement factories with PII canaries (test-only)."""

import csv
import io
import random
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Any

from hypothesis import strategies as st
from hypothesis.strategies import SearchStrategy

from budget.config import Config
from budget.models import Category, CleanTxn

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

CANARIES: dict[str, str] = {
    "name": "QZXCANARY VLMTEST",
    "card": "4539 1488 0343 6467",
    "email": "canary.qzx@example.com",
    "phone": "416-555-0199",
    "postal": "M5V 3L9",
    "address": "77 QZXCANARY STREET",
    "ref": "8800112233",
}
NEUTRAL: dict[str, str] = {
    "name": "TEST HOLDER",
    "card": "0000",
    "email": "none",
    "phone": "none",
    "postal": "XXX",
    "address": "NONE",
    "ref": "REF",
}
P2P = (
    f"INTERAC E-TRANSFER TO {CANARIES['name']} {CANARIES['email']} {CANARIES['phone']}"
)

AMEX_HEADER = [
    "Date",
    "Date Processed",
    "Description",
    "Cardmember",
    "Card Number",
    "Amount",
    "Address",
    "Postal Code",
    "Reference",
]
ROGERS_HEADER = [
    "Date",
    "Posted Date",
    "Reference Number",
    "Activity Type",
    "Activity Status",
    "Card Number",
    "Merchant Category Description",
    "Merchant Name",
    "Merchant City",
    "Merchant Postal Code",
    "Amount",
    "Name on Card",
]


@dataclass(frozen=True)
class FakeTxn:
    date: date
    merchant: str
    amount_cents: int
    category_hint: str | None


def luhn_card(rng: random.Random, length: int = 16) -> str:
    body = [rng.randrange(10) for _ in range(length - 1)]
    total = 0
    for i, d in enumerate(reversed(body)):  # check digit not yet appended
        if i % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return "".join(map(str, body)) + str((10 - total % 10) % 10)


def _plain(cents: int) -> str:
    return f"{'-' if cents < 0 else ''}{abs(cents) // 100}.{abs(cents) % 100:02d}"


def _dollars(cents: int) -> str:
    return f"{'-' if cents < 0 else ''}${abs(cents) // 100:,}.{abs(cents) % 100:02d}"


def _with_p2p(rows: list[FakeTxn], inject: bool) -> list[FakeTxn]:
    if not inject:
        return rows
    return [*rows, FakeTxn(date(2026, 3, 7), P2P, 5000, None)]


def _csv(header: list[str], lines: list[list[str]]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(header)
    w.writerows(lines)
    return buf.getvalue()


def amex_csv(rows: list[FakeTxn], *, inject_canaries: bool = True) -> bytes:
    c = CANARIES if inject_canaries else NEUTRAL
    lines = [
        [
            f"{t.date:%d} {t.date:%b}. {t.date:%Y}",
            f"{t.date:%d} {t.date:%b}. {t.date:%Y}",
            t.merchant,
            c["name"],
            c["card"],
            _plain(t.amount_cents),
            f"{c['address']} {c['email']} {c['phone']}",
            c["postal"],
            c["ref"],
        ]
        for t in _with_p2p(rows, inject_canaries)
    ]
    return _csv(AMEX_HEADER, lines).encode("utf-8-sig")


def rogers_csv(
    rows: list[FakeTxn], *, inject_canaries: bool = True, pending: int = 0
) -> bytes:
    c = CANARIES if inject_canaries else NEUTRAL
    all_rows = _with_p2p(rows, inject_canaries)
    extra = [
        FakeTxn(date(2026, 3, 8), f"HOLD STORE {i}", 100, None) for i in range(pending)
    ]
    lines = [
        [
            f"{t.date:%Y-%m-%d}",
            f"{t.date:%Y-%m-%d}",
            c["ref"],
            "TRANS",
            status,
            c["card"],
            t.category_hint or "",
            t.merchant,
            f"{c['email']} {c['phone']}",
            c["postal"],
            _dollars(t.amount_cents),
            f"{c['name']} {c['address']}",
        ]
        for t, status in [(r, "APPROVED") for r in all_rows]
        + [(r, "PENDING") for r in extra]
    ]
    return _csv(ROGERS_HEADER, lines).encode()


def ofx_file(rows: list[FakeTxn], org: str | None = "ROGERS BANK") -> bytes:
    fi = "" if org is None else f"<FI><ORG>{org}<FID>1</FI>"
    card = CANARIES["card"].replace(" ", "")
    trns = "".join(
        f"<STMTTRN><TRNTYPE>{'DEBIT' if t.amount_cents > 0 else 'CREDIT'}"
        f"<DTPOSTED>{t.date:%Y%m%d}<TRNAMT>{_plain(-t.amount_cents)}"
        f"<FITID>{CANARIES['ref']}{i}<NAME>{t.merchant[:32]}"
        f"<MEMO>{CANARIES['name']} {CANARIES['address']}</STMTTRN>\n"
        for i, t in enumerate(rows)
    )
    body = (
        "OFXHEADER:100\nDATA:OFXSGML\nVERSION:102\nSECURITY:NONE\nENCODING:USASCII\n"
        "CHARSET:1252\nCOMPRESSION:NONE\nOLDFILEUID:NONE\nNEWFILEUID:NONE\n\n"
        "<OFX><SIGNONMSGSRSV1><SONRS><STATUS><CODE>0<SEVERITY>INFO</STATUS>"
        f"<DTSERVER>20261127<LANGUAGE>ENG{fi}</SONRS></SIGNONMSGSRSV1>\n"
        "<CREDITCARDMSGSRSV1><CCSTMTTRNRS><TRNUID>1<STATUS><CODE>0<SEVERITY>INFO</STATUS>"
        f"<CCSTMTRS><CURDEF>CAD<CCACCTFROM><ACCTID>{card}</CCACCTFROM>\n"
        f"<BANKTRANLIST><DTSTART>20240101<DTEND>20261231\n{trns}</BANKTRANLIST>\n<LEDGERBAL><BALAMT>0<DTASOF>20261127</LEDGERBAL>\n"
        "</CCSTMTRS></CCSTMTTRNRS></CREDITCARDMSGSRSV1></OFX>\n"
    )
    return body.encode("ascii")


_WORDS = [
    "COFFEE",
    "MARKET",
    "GROCERY",
    "TRANSIT",
    "PHARMACY",
    "BOOKS",
    "CINEMA",
    "FUEL",
    "BAKERY",
    "DINER",
]
fake_txns: SearchStrategy[list[FakeTxn]] = st.lists(
    st.builds(
        FakeTxn,
        date=st.dates(date(2024, 1, 1), date(2026, 12, 31)),
        merchant=st.lists(st.sampled_from(_WORDS), min_size=1, max_size=3).map(
            " ".join
        ),
        amount_cents=st.integers(-50_000, 500_000).filter(lambda x: x != 0),
        category_hint=st.sampled_from([None, "Grocery Stores", "Restaurants", "Fuel"]),
    ),
    max_size=30,
)


def _seed_txn(i: int, d: str, merchant: str, cents: int, cat: str) -> CleanTxn:
    return CleanTxn(
        f"seed{i:02d}",
        "amex_ca",
        date.fromisoformat(d),
        merchant,
        merchant,
        cents,
        Category(cat),
    )


# Fixed synthetic DB for API tests and contract fixtures: 4 months, a Groceries
# spike in 2026-08, a monthly NETFLIX, an Uncategorized merchant. No canaries.
API_SEED: list[CleanTxn] = [
    _seed_txn(i, *row)
    for i, row in enumerate(
        [
            ("2026-05-03", "NETFLIX", 1599, "Subscriptions"),
            ("2026-06-03", "NETFLIX", 1599, "Subscriptions"),
            ("2026-07-03", "NETFLIX", 1599, "Subscriptions"),
            ("2026-08-03", "NETFLIX", 1599, "Subscriptions"),
            ("2026-05-10", "LOBLAWS", 10000, "Groceries"),
            ("2026-06-10", "LOBLAWS", 10000, "Groceries"),
            ("2026-07-10", "LOBLAWS", 10000, "Groceries"),
            ("2026-08-10", "LOBLAWS", 20000, "Groceries"),
            ("2026-08-15", "FARM BOY", 4000, "Groceries"),
            ("2026-06-12", "PIZZA PLACE", 2500, "Dining"),
            ("2026-08-12", "PIZZA PLACE", 3000, "Dining"),
            ("2026-07-05", "ZZQX THING", 800, "Uncategorized"),
            ("2026-08-05", "ZZQX THING", 1200, "Uncategorized"),
            ("2026-08-25", "PAYMENT THANK YOU", -50000, "Card payment"),
        ]
    )
]


def api_client(
    cfg: Config, static_dir: Path | None = None, dev: bool = False, **kw: Any
) -> "TestClient":
    from fastapi.testclient import TestClient

    from budget.api import create_app

    return TestClient(
        create_app(cfg, static_dir, dev), base_url="http://127.0.0.1:8765", **kw
    )


def _pdf_esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def pdf_file(pages: list[list[str]]) -> bytes:
    """Minimal text-only PDF: one Helvetica line per entry, one page per list."""
    n = len(pages)
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        (
            "<< /Type /Pages /Kids ["
            + " ".join(f"{3 + 2 * i} 0 R" for i in range(n))
            + f"] /Count {n} >>"
        ).encode(),
    ]
    font = 3 + 2 * n
    for i, lines in enumerate(pages):
        body = (
            "BT /F1 10 Tf 12 TL 40 780 Td "
            + " ".join(f"({_pdf_esc(ln)}) Tj T*" for ln in lines)
            + " ET"
        )
        objs.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Contents {4 + 2 * i} 0 R "
            f"/Resources << /Font << /F1 {font} 0 R >> >> >>".encode()
        )
        raw = body.encode("latin-1")
        objs.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(raw), raw))
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    out = b"%PDF-1.4\n"
    offsets = []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (i, o)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objs) + 1,
        xref,
    )
    return out
