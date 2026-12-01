"""HTTP surface only: validation and wiring; computation lives in views."""

import sqlite3
from collections import Counter
from collections.abc import AsyncIterator
from contextlib import closing
from typing import Annotated, Any

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, StringConstraints, field_validator

from budget.analytics import to_frame
from budget.api import views
from budget.models import Category
from budget.parsers.errors import ParseError, UnknownFormatError
from budget.pipeline import import_bytes
from budget.privacy.guard import PiiLeakError
from budget.store.db import connect, fetch_txns

# ASCII digits only; Rust-regex `$` is end-of-text, so "2026-03\n" fails.
Month = Annotated[str, Query(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")]


# shortcut: async handlers run sqlite on the event loop (sqlite3 objects are
# thread-bound); fine for one local user, move to a thread if it ever blocks.
async def _db(request: Request) -> AsyncIterator[sqlite3.Connection]:
    with closing(connect(request.app.state.cfg.db_path)) as conn:
        yield conn


Conn = Annotated[sqlite3.Connection, Depends(_db)]


async def _frame(conn: Conn) -> pd.DataFrame:
    return to_frame(fetch_txns(conn))


Frame = Annotated[pd.DataFrame, Depends(_frame)]


class ReviewIn(BaseModel):
    merchant: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    category: Category

    @field_validator("category")
    @classmethod
    def _not_uncategorized(cls, v: Category) -> Category:
        if v is Category.UNCATEGORIZED:
            raise ValueError("category must not be Uncategorized")
        return v


class TxnCategoryIn(BaseModel):
    id: Annotated[str, StringConstraints(min_length=1, max_length=64)]
    category: Category


MAX_UPLOAD = 20 * 1024 * 1024

router = APIRouter(prefix="/api")


@router.get("/categories")
async def categories() -> list[str]:
    return [c.value for c in Category]


@router.get("/months")
async def months(df: Frame) -> list[str]:
    return views.months(df)


@router.get("/overview")
async def overview(df: Frame, month: Month) -> dict[str, Any]:
    if df.empty:
        raise HTTPException(404, "no data")
    return views.overview(df, month)


@router.get("/trends")
async def trends(df: Frame) -> dict[str, Any]:
    return views.trends(df)


@router.get("/merchants")
async def merchants(
    df: Frame, month: Month, category: Category | None = None
) -> list[dict[str, Any]]:
    return views.merchants(df, month, category)


@router.get("/transactions")
async def transactions(conn: Conn, month: Month) -> list[dict[str, Any]]:
    return views.transactions(conn, month)


@router.post("/transactions/category")
async def set_transaction_category(body: TxnCategoryIn, conn: Conn) -> dict[str, int]:
    out = views.apply_txn_category(conn, body.id, body.category)
    if out["updated"] == 0:
        raise HTTPException(404, "no such transaction")
    return out


@router.get("/subscriptions")
async def subscriptions(df: Frame) -> list[dict[str, Any]]:
    return views.subscriptions(df)


@router.get("/review")
async def review_queue(conn: Conn) -> list[dict[str, Any]]:
    return views.review_queue(conn)


@router.post("/review")
async def apply_review(body: ReviewIn, conn: Conn, request: Request) -> dict[str, int]:
    cfg = request.app.state.cfg
    return views.apply_review(conn, cfg.rules_path, body.merchant, body.category)


@router.post("/import")
async def import_statement(request: Request, conn: Conn) -> dict[str, Any]:
    """Raw file body, held in memory only (P4). The reply carries counts, never text."""
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "file too large")
    try:
        r = import_bytes(bytes(data), conn, request.app.state.cfg)
    except (PiiLeakError, ParseError, UnknownFormatError) as e:
        raise HTTPException(422, str(e)) from None  # messages carry no statement text
    return {
        "source": r.source,
        "parsed": r.parsed,
        "added": r.added,
        "duplicates": r.skipped_duplicates,
        "pending_skipped": r.skipped_pending,
        "overlap": r.overlap,
        "uncategorized": r.uncategorized,
        "removed": dict(Counter(k for c in r.changes for k in c.removed)),
    }


@router.get("")
@router.get("/{rest:path}")
async def unknown(rest: str = "") -> None:
    raise HTTPException(404, "Not Found")  # never fall through to the SPA index
