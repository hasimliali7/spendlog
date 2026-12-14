# spendlog

A small personal expense tracking API built with **FastAPI** and **aiosqlite** (plain SQL, no ORM).

## Features

- Add, list, read, edit (PATCH) and delete expenses
- Filter by category and date range, with `limit` / `offset` paging
- Spending summary per category
- Bearer-token protection on every `/expenses` route
- Money stored as whole cents, so totals are exact
- Input validation with clear `422` errors

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

export SPENDLOG_TOKEN="choose-a-long-random-string"   # Windows: set SPENDLOG_TOKEN=...
uvicorn spendlog.server:app --reload
```

Interactive docs: <http://127.0.0.1:8000/docs> (press **Authorize** and paste your token).

The app refuses to start if `SPENDLOG_TOKEN` is not set.

## Example

```bash
curl -X POST http://127.0.0.1:8000/expenses \
  -H "Authorization: Bearer $SPENDLOG_TOKEN" -H "Content-Type: application/json" \
  -d '{"title":"Lunch","amount":"12.50","category":"food","spent_on":"2025-03-01"}'
```

## Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/expenses` | Create an expense |
| GET | `/expenses` | List (`category`, `start`, `end`, `limit`, `offset`) |
| GET | `/expenses/summary` | Totals per category (`start`, `end`) |
| GET | `/expenses/{id}` | Read one |
| PATCH | `/expenses/{id}` | Change some fields |
| DELETE | `/expenses/{id}` | Delete |
| GET | `/health` | Liveness check (no token) |

Categories: `food`, `transport`, `housing`, `health`, `fun`, `other`.
Amounts are decimals with at most 2 places and are returned as strings (`"12.50"`).

## Project layout

```
spendlog/
  server.py    app setup, startup checks, request timing
  routes.py    HTTP endpoints
  guard.py     bearer-token check
  models.py    request/response schemas
  store.py     all SQL
  settings.py  environment variables
tests/         pytest suite
```

## Configuration

| Variable | Meaning | Default |
|----------|---------|---------|
| `SPENDLOG_TOKEN` | API secret | required |
| `SPENDLOG_DB` | SQLite file path | `spendlog.sqlite3` |

## Tests

```bash
pytest
```

## Limitations

One shared token instead of user accounts, no migrations. If you change the table
definition, delete the existing `.sqlite3` file while developing.
