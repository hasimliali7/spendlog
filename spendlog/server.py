"""Builds the FastAPI app: startup checks, request timing, routers."""

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from . import store
from .routes import router
from .settings import api_secret, db_file

log = logging.getLogger("spendlog")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    api_secret()  # fail fast if the token is not configured
    await store.create_schema()
    log.info("Using database file %s", db_file())
    yield


app = FastAPI(title="spendlog", version="0.1.0", lifespan=lifespan)


@app.middleware("http")
async def timing(request: Request, call_next):
    began = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Process-Time-Ms"] = f"{(time.perf_counter() - began) * 1000:.1f}"
        return response
    finally:
        elapsed = (time.perf_counter() - began) * 1000
        log.info("%s %s %d %.1fms", request.method, request.url.path, status_code, elapsed)


app.include_router(router)


@app.get("/health", tags=["meta"])
async def health():
    return {"ok": True}
