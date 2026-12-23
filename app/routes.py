"""Thin HTTP adapters for the synchronous reservation service."""

from contextlib import closing
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Path, Query, Response

from .models import Booking, Error, Held, Hold, Movie, Released, SeatMap, Show, WithToken
from .services import Ledger, Result

Key = Annotated[
    str,
    Header(
        alias="Idempotency-Key",
        pattern=r"^[A-Za-z0-9._:-]{1,128}$",
        description="Use a random UUID per operation. Keep the same key and body on retry.",
    ),
]
WRITE_ERRORS = {
    400: {"model": Error, "description": "Malformed JSON"},
    404: {"model": Error, "description": "Unknown show or seat"},
    409: {"model": Error, "description": "Seat, token or idempotency conflict"},
}


def reply(result: Result, response: Response, ledger: Ledger) -> dict:
    """The transaction has finished before we translate a business error to HTTP."""
    status, data = result
    if status >= 400:
        raise HTTPException(status_code=status, detail=data["detail"])
    response.status_code = status
    response.headers["Cache-Control"] = "no-store"
    # The body of a replay stays identical, but the current time keeps the UI honest.
    response.headers["X-Server-Time"] = str(ledger.clock())
    return data


def make_router(ledger: Ledger) -> APIRouter:
    router = APIRouter(responses={
        503: {"model": Error, "description": "Database unavailable. Retry with the same key."}
    })
    validation = {422: {"model": Error, "description": "Invalid request fields"}}

    @router.get("/health")
    def health() -> dict:
        """Check that the application can actually read its database."""
        with closing(ledger.database.connect()) as db:
            db.execute("SELECT 1 FROM shows LIMIT 1").fetchone()
            return {"status": "ok", "hold_seconds": ledger.ttl}

    @router.get("/movies", response_model=list[Movie])
    def movies() -> list[dict]:
        return ledger.movies()

    @router.get("/shows", response_model=list[Show], responses=validation)
    def shows(movie_id: Annotated[int | None, Query(gt=0, le=2**63 - 1)] = None) -> list[dict]:
        return ledger.shows(movie_id)

    @router.get(
        "/shows/{show_id}/seats", response_model=SeatMap,
        responses={**validation, 404: {"model": Error, "description": "Unknown show"}},
    )
    def seats(show_id: Annotated[int, Path(gt=0, le=2**63 - 1)], response: Response) -> dict:
        snapshot = ledger.seats(show_id)
        if snapshot is None:
            raise HTTPException(404, "Show not found.")
        response.headers["Cache-Control"] = "no-store"
        return snapshot

    write_responses = {**validation, **WRITE_ERRORS}

    @router.post("/reservations/hold", status_code=201, response_model=Held, responses=write_responses)
    def hold(body: Hold, key: Key, response: Response) -> dict:
        """Create a temporary hold. expires_at is Unix time in seconds."""
        return reply(ledger.change("hold", body, key), response, ledger)

    @router.post("/reservations/confirm", response_model=Booking, responses=write_responses)
    def confirm(body: WithToken, key: Key, response: Response) -> dict:
        """Turn a live hold into one persistent booking."""
        return reply(ledger.change("confirm", body, key), response, ledger)

    @router.post("/reservations/cancel", response_model=Released, responses=write_responses)
    def cancel(body: WithToken, key: Key, response: Response) -> dict:
        """Release a live hold immediately."""
        return reply(ledger.change("cancel", body, key), response, ledger)

    return router
