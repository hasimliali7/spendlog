"""All SQL lives here. Nothing in this file knows about HTTP."""

from collections.abc import AsyncIterator
from datetime import date
from decimal import Decimal
from typing import Any

import aiosqlite

from .settings import db_file

SCHEMA = """
CREATE TABLE IF NOT EXISTS expenses (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    title        TEXT    NOT NULL,
    cents        INTEGER NOT NULL CHECK (cents > 0),
    category     TEXT    NOT NULL,
    spent_on     TEXT    NOT NULL,   -- ISO date text
    note         TEXT
)
"""

# Columns a client may change. Used to build UPDATE statements, so it must
# stay a fixed whitelist and never contain user input.
_EDITABLE = ("title", "category", "spent_on", "note")


def to_cents(amount: Decimal) -> int:
    return int((amount * 100).to_integral_value())


def from_cents(cents: int) -> Decimal:
    return Decimal(cents).scaleb(-2)


def _shape(row: aiosqlite.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "title": row["title"],
        "amount": from_cents(row["cents"]),
        "category": row["category"],
        "spent_on": date.fromisoformat(row["spent_on"]),
        "note": row["note"],
    }


async def create_schema() -> None:
    async with aiosqlite.connect(db_file()) as conn:
        await conn.execute(SCHEMA)
        await conn.commit()


async def open_conn() -> AsyncIterator[aiosqlite.Connection]:
    """FastAPI dependency: a fresh connection per request, always closed."""
    async with aiosqlite.connect(db_file()) as conn:
        conn.row_factory = aiosqlite.Row
        yield conn


async def insert(conn: aiosqlite.Connection, data: dict[str, Any]) -> int:
    cur = await conn.execute(
        "INSERT INTO expenses (title, cents, category, spent_on, note) "
        "VALUES (?, ?, ?, ?, ?)",
        (
            data["title"],
            to_cents(data["amount"]),
            data["category"],
            data["spent_on"].isoformat(),
            data.get("note"),
        ),
    )
    await conn.commit()
    return cur.lastrowid


async def fetch_one(conn: aiosqlite.Connection, expense_id: int) -> dict[str, Any] | None:
    async with conn.execute("SELECT * FROM expenses WHERE id = ?", (expense_id,)) as cur:
        row = await cur.fetchone()
    return _shape(row) if row else None


def _where(category: str | None, start: date | None, end: date | None):
    clauses, params = [], []
    if category:
        clauses.append("category = ?")
        params.append(category)
    if start:
        clauses.append("spent_on >= ?")
        params.append(start.isoformat())
    if end:
        clauses.append("spent_on <= ?")
        params.append(end.isoformat())
    sql = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    return sql, params


async def fetch_page(
    conn: aiosqlite.Connection,
    *,
    category: str | None,
    start: date | None,
    end: date | None,
    limit: int,
    offset: int,
) -> list[dict[str, Any]]:
    where, params = _where(category, start, end)
    sql = f"SELECT * FROM expenses{where} ORDER BY spent_on DESC, id DESC LIMIT ? OFFSET ?"
    async with conn.execute(sql, [*params, limit, offset]) as cur:
        rows = await cur.fetchall()
    return [_shape(r) for r in rows]


async def update(conn: aiosqlite.Connection, expense_id: int, changes: dict[str, Any]) -> bool:
    sets, params = [], []
    if "amount" in changes:
        sets.append("cents = ?")
        params.append(to_cents(changes["amount"]))
    for column in _EDITABLE:
        if column in changes:
            value = changes[column]
            sets.append(f"{column} = ?")
            params.append(value.isoformat() if isinstance(value, date) else value)
    cur = await conn.execute(
        f"UPDATE expenses SET {', '.join(sets)} WHERE id = ?", [*params, expense_id]
    )
    await conn.commit()
    return cur.rowcount > 0


async def remove(conn: aiosqlite.Connection, expense_id: int) -> bool:
    cur = await conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    await conn.commit()
    return cur.rowcount > 0


async def totals(
    conn: aiosqlite.Connection, start: date | None, end: date | None
) -> list[dict[str, Any]]:
    where, params = _where(None, start, end)
    sql = (
        "SELECT category, COUNT(*) AS n, SUM(cents) AS cents "
        f"FROM expenses{where} GROUP BY category ORDER BY cents DESC"
    )
    async with conn.execute(sql, params) as cur:
        rows = await cur.fetchall()
    return [
        {"category": r["category"], "count": r["n"], "total": from_cents(r["cents"])}
        for r in rows
    ]
