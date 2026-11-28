import io
import logging
from decimal import ROUND_HALF_UP, Decimal

from ofxtools.Parser import OFXTree

from budget.models import RawRow
from budget.parsers.errors import ParseError


def _source(org: str) -> str:
    org = org.upper()
    if "ROGERS" in org:
        return "rogers"
    if "AMEX" in org or "AMERICAN EXPRESS" in org:
        return "amex_ca"
    return "ofx"


def _read(data: bytes) -> tuple[str, list[RawRow]] | None:
    """ofxtools errors can quote content, so report failure as None, never the error."""
    try:
        tree = OFXTree()
        tree.parse(io.BytesIO(data))
        ofx = tree.convert()
        rows = [
            RawRow(
                n,
                t.dtposted.date(),
                t.name or "",
                -int((t.trnamt * 100).quantize(Decimal(1), ROUND_HALF_UP)),
                None,
            )
            for n, t in enumerate(
                (t for s in ofx.statements for t in s.transactions), 1
            )
        ]
        # <FI> is optional in OFX; without it the source is the generic "ofx".
        return _source((ofx.fi.org if ofx.fi is not None else None) or ""), rows
    except Exception:  # any failure must not leak statement text
        return None


def parse_ofx(data: bytes) -> tuple[str, list[RawRow]]:
    """Read only ORG, DTPOSTED, TRNAMT and NAME; MEMO, ACCTID, FITID are never touched.

    The error is raised outside the except block so no content-bearing context chains.
    """
    # ofxtools DEBUG-logs raw tag values (ACCTID, MEMO); re-silence each call (P5).
    log = logging.getLogger("ofxtools")
    log.setLevel(logging.CRITICAL + 1)
    log.propagate = False
    if not any(isinstance(h, logging.NullHandler) for h in log.handlers):
        log.addHandler(logging.NullHandler())
    result = _read(data)
    if result is None:
        raise ParseError(0, "OFX")
    return result
