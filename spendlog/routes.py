"""HTTP endpoints. Thin on purpose: validate, call the store, shape the reply."""

from datetime import date
from typing import Annotated

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from . import store
from .guard import authorize
from .models import Category, ExpenseIn, ExpenseOut, ExpensePatch, Summary

# Every route below needs the bearer token.
router = APIRouter(prefix="/expenses", tags=["expenses"], dependencies=[Depends(authorize)])

Conn = Annotated[aiosqlite.Connection, Depends(store.open_conn)]


def _missing(expense_id: int) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"Expense {expense_id} not found")


@router.post("", response_model=ExpenseOut, status_code=status.HTTP_201_CREATED)
async def add_expense(body: ExpenseIn, conn: Conn):
    new_id = await store.insert(conn, body.model_dump())
    return await store.fetch_one(conn, new_id)


@router.get("", response_model=list[ExpenseOut])
async def browse_expenses(
    conn: Conn,
    category: Category | None = None,
    start: date | None = Query(None, description="Earliest date, inclusive"),
    end: date | None = Query(None, description="Latest date, inclusive"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    return await store.fetch_page(
        conn, category=category, start=start, end=end, limit=limit, offset=offset
    )


# Declared before "/{expense_id}" so "summary" is not parsed as an id.
@router.get("/summary", response_model=Summary)
async def spending_summary(conn: Conn, start: date | None = None, end: date | None = None):
    rows = await store.totals(conn, start, end)
    return {"grand_total": sum((r["total"] for r in rows), start=0), "by_category": rows}


@router.get("/{expense_id}", response_model=ExpenseOut)
async def read_expense(expense_id: int, conn: Conn):
    found = await store.fetch_one(conn, expense_id)
    if found is None:
        raise _missing(expense_id)
    return found


@router.patch("/{expense_id}", response_model=ExpenseOut)
async def edit_expense(expense_id: int, body: ExpensePatch, conn: Conn):
    changes = body.model_dump(exclude_unset=True)
    if not await store.update(conn, expense_id, changes):
        raise _missing(expense_id)
    return await store.fetch_one(conn, expense_id)


@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_expense(expense_id: int, conn: Conn):
    if not await store.remove(conn, expense_id):
        raise _missing(expense_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
