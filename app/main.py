"""Run from the project directory with python -m uvicorn app.main:app."""

import os
import sqlite3
import time
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .database import Database
from .routes import make_router
from .services import Ledger

STATIC = Path(__file__).parent / "static"


def create_app(
    path: Path | None = None,
    ttl: int | None = None,
    clock: Callable[[], float] = time.time,
    timeout: float = 20.0,
) -> FastAPI:
    """Tests can supply a disposable file and clock. Importing this module creates no DB."""
    db = Database(path or Path(os.getenv("SEATLOCK_DB", "seatlock.db")), timeout)
    if ttl is None:
        ttl = int(os.getenv("SEATLOCK_TTL", "120"))
    ledger = Ledger(db, ttl, clock)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db.initialize()
        yield

    app = FastAPI(title="SeatLock", version="2.0", lifespan=lifespan)
    app.include_router(make_router(ledger))
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.get("/", include_in_schema=False)
    def home() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, error: RequestValidationError) -> JSONResponse:
        # Keep submitted secrets out of error responses.
        first = error.errors()[0]
        if first["type"] == "json_invalid":
            return JSONResponse({"detail": "Malformed JSON."}, status_code=400)
        field = ".".join(str(part) for part in first["loc"])
        return JSONResponse({"detail": f"{field}: {first['msg']}"}, status_code=422)

    @app.exception_handler(sqlite3.OperationalError)
    async def unavailable(request: Request, error: sqlite3.OperationalError) -> JSONResponse:
        return JSONResponse(
            {"detail": "Database unavailable. Retry with the same key."},
            status_code=503,
            headers={"Retry-After": "1"},
        )

    return app


app = create_app()
