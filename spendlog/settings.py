"""Runtime configuration, read from environment variables on demand."""

import os


def db_file() -> str:
    # Read lazily so tests (or a deploy script) can point to another file.
    return os.getenv("SPENDLOG_DB", "spendlog.sqlite3")


def api_secret() -> str:
    # No built-in default on purpose: a forgotten secret must stop the app,
    # not silently leave it protected by a well-known value.
    secret = os.getenv("SPENDLOG_TOKEN", "").strip()
    if not secret:
        raise RuntimeError("Environment variable SPENDLOG_TOKEN is not set")
    return secret
