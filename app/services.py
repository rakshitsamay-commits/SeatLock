"""Seat transitions. Start with Ledger.change, then read _apply."""

import json
import secrets
import sqlite3
import time
from collections.abc import Callable
from contextlib import closing
from typing import Literal

from .database import Database
from .models import Hold, WithToken

Action = Literal["hold", "confirm", "cancel"]
Result = tuple[int, dict]

# Bookings are the source of truth for confirmation. Expiry needs no background job.
# Both readers and writers use this expression, with the server time bound to ?.
SEAT_QUERY = """
    SELECT s.seat,
           CASE WHEN b.booking_id IS NOT NULL THEN 'CONFIRMED'
                WHEN s.expires_at > ? THEN 'HELD'
                ELSE 'AVAILABLE' END AS state
    FROM seats s LEFT JOIN bookings b
    ON b.show_id = s.show_id AND b.seat = s.seat
    WHERE s.show_id = ?
"""


class Ledger:
    def __init__(self, database: Database, ttl: int = 120, clock: Callable[[], float] = time.time):
        if type(ttl) is not int or ttl < 1:
            raise ValueError("Hold duration must be a positive whole number of seconds.")
        self.database = database
        self.ttl = ttl
        self.clock = clock

    def movies(self) -> list[dict]:
        with closing(self.database.connect()) as db:
            return [dict(row) for row in db.execute("SELECT * FROM movies ORDER BY id")]

    def shows(self, movie_id: int | None = None) -> list[dict]:
        with closing(self.database.connect()) as db:
            if movie_id is None:
                rows = db.execute("SELECT * FROM shows ORDER BY movie_id, starts_at")
            else:
                rows = db.execute(
                    "SELECT * FROM shows WHERE movie_id=? ORDER BY starts_at", (movie_id,)
                )
            return [dict(row) for row in rows]

    def seats(self, show_id: int) -> dict | None:
        """Return a public snapshot, with A10 after A9. Never select the token."""
        with closing(self.database.connect()) as db:
            now = self.clock()
            rows = db.execute(
                SEAT_QUERY + " ORDER BY substr(s.seat,1,1), length(s.seat), s.seat",
                (now, show_id),
            )
            seats = [dict(row) for row in rows]
            if not seats:  # All seeded shows have inventory.
                return None
            return {"show_id": show_id, "server_time": now, "seats": seats}

    def change(self, action: Action, body: Hold, key: str) -> Result:
        """Commit one decision and its retry record together, or neither."""
        fingerprint = json.dumps([action, body.model_dump()], sort_keys=True)
        with closing(self.database.connect()) as db, db:
            # Serialize writers BEFORE checking either the key or seat.
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT * FROM requests WHERE request_id=?", (key,)).fetchone()
            if old:
                if old["fingerprint"] != fingerprint:
                    return 409, {"detail": "This key already belongs to a different request."}
                return old["status"], json.loads(old["response"])

            # Waiting for another writer may have used up the remaining hold time.
            status, result = self._apply(db, action, body, self.clock())
            db.execute(
                "INSERT INTO requests(request_id, fingerprint, status, response) VALUES (?,?,?,?)",
                (key, fingerprint, status, json.dumps(result)),
            )
            return status, result

    def _apply(self, db: sqlite3.Connection, action: Action, body: Hold, now: float) -> Result:
        """Caller owns the write transaction. Only the addressed seat can change."""
        position = (body.show_id, body.seat)
        seat = {"show_id": body.show_id, "seat": body.seat}
        row = db.execute(SEAT_QUERY + " AND s.seat=?", (now, *position)).fetchone()
        if row is None:
            show = db.execute("SELECT 1 FROM shows WHERE id=?", (body.show_id,)).fetchone()
            return 404, {"detail": "Seat not found." if show else "Show not found."}

        if action == "hold":
            if row["state"] != "AVAILABLE":
                return 409, {"detail": "This seat is already held or booked."}
            token = secrets.token_urlsafe(24)
            deadline = now + self.ttl
            # Overwrites any expired token. Historical requests keep their old reply.
            db.execute(
                "UPDATE seats SET token=?, expires_at=? WHERE show_id=? AND seat=?",
                (token, deadline, *position),
            )
            return 201, {**seat, "state": "HELD", "token": token, "expires_at": deadline}

        if not isinstance(body, WithToken) or action not in ("cancel", "confirm"):
            raise ValueError("Expected a token and a supported action.")
        if row["state"] != "HELD":
            return 409, {"detail": "The hold expired or is no longer active."}

        # The token must match this exact show and seat. A stale token changes zero rows.
        cleared = db.execute(
            """UPDATE seats SET token=NULL, expires_at=NULL
               WHERE show_id=? AND seat=? AND token=?""",
            (*position, body.token),
        )
        if cleared.rowcount != 1:
            return 409, {"detail": "This token does not match the current hold."}
        if action == "cancel":
            return 200, {**seat, "state": "AVAILABLE"}

        booking_id = "SL-" + secrets.token_hex(8).upper()
        db.execute(
            "INSERT INTO bookings(booking_id, show_id, seat, confirmed_at) VALUES (?,?,?,?)",
            (booking_id, *position, now),
        )
        return 200, {**seat, "state": "CONFIRMED", "booking_id": booking_id}
