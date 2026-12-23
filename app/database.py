"""Schema, sample cinema and per-operation SQLite connections."""

import sqlite3
from contextlib import closing
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS movies (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL UNIQUE,
    genre TEXT NOT NULL,
    minutes INTEGER NOT NULL CHECK (minutes > 0)
);
CREATE TABLE IF NOT EXISTS shows (
    id INTEGER PRIMARY KEY,
    movie_id INTEGER NOT NULL REFERENCES movies(id),
    screen INTEGER NOT NULL CHECK (screen > 0),
    starts_at TEXT NOT NULL,
    price_inr INTEGER NOT NULL CHECK (price_inr > 0),
    UNIQUE (screen, starts_at)
);
CREATE INDEX IF NOT EXISTS shows_by_movie ON shows(movie_id, starts_at);

CREATE TABLE IF NOT EXISTS seats (
    show_id INTEGER NOT NULL REFERENCES shows(id),
    seat TEXT NOT NULL,
    token TEXT UNIQUE,
    expires_at REAL,
    PRIMARY KEY (show_id, seat),
    CHECK ((token IS NULL) = (expires_at IS NULL))
);
CREATE TABLE IF NOT EXISTS bookings (
    booking_id TEXT PRIMARY KEY NOT NULL,
    show_id INTEGER NOT NULL,
    seat TEXT NOT NULL,
    confirmed_at REAL NOT NULL,
    FOREIGN KEY (show_id, seat) REFERENCES seats(show_id, seat),
    UNIQUE (show_id, seat)
);
CREATE TABLE IF NOT EXISTS requests (
    request_id TEXT PRIMARY KEY NOT NULL,
    fingerprint TEXT NOT NULL,
    status INTEGER NOT NULL CHECK (status IN (200, 201, 404, 409)),
    response TEXT NOT NULL
);
"""

MOVIES = [
    (1, "Beyond Orbit", "Sci-Fi", 148),
    (2, "Redline", "Action", 126),
    (3, "The Lost Vale", "Adventure", 135),
]
# A fixed demo programme. Times are local cinema times, without a calendar date.
SHOWS = [
    (1, 1, 1, "11:30", 250), (2, 1, 1, "15:15", 300), (3, 1, 1, "19:30", 350),
    (4, 2, 2, "12:00", 220), (5, 2, 2, "16:00", 270), (6, 2, 2, "20:45", 320),
    (7, 3, 3, "10:15", 200), (8, 3, 3, "14:30", 250), (9, 3, 3, "18:15", 300),
]


def journal_mode(version: tuple[int, ...]) -> str:
    """Avoid the SQLite WAL-reset bug on unpatched runtimes (see learning/08)."""
    patched = (
        version >= (3, 51, 3)
        or (3, 50, 7) <= version < (3, 51, 0)
        or (3, 44, 6) <= version < (3, 45, 0)
    )
    return "wal" if patched else "delete"


class Database:
    def __init__(self, path: Path, timeout: float = 20.0):
        self.path = path
        self.timeout = timeout

    def connect(self) -> sqlite3.Connection:
        """Open and use the connection in the same worker thread."""
        db = sqlite3.connect(self.path, timeout=self.timeout, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def initialize(self) -> None:
        """Create missing tables and seed each row only once, even after restart."""
        with closing(self.connect()) as db:
            if journal_mode(sqlite3.sqlite_version_info) == "wal":
                db.execute("PRAGMA journal_mode=WAL")
            else:
                db.execute("PRAGMA journal_mode=DELETE")
            db.executescript(SCHEMA)
            with db:
                db.execute("BEGIN IMMEDIATE")
                db.executemany(
                    "INSERT INTO movies VALUES (?, ?, ?, ?) ON CONFLICT(id) DO NOTHING",
                    MOVIES,
                )
                db.executemany(
                    "INSERT INTO shows VALUES (?, ?, ?, ?, ?) ON CONFLICT(id) DO NOTHING",
                    SHOWS,
                )
                inventory = [
                    (show[0], f"{row}{number}")
                    for show in SHOWS
                    for row in "ABCDE"
                    for number in range(1, 11)
                ]
                db.executemany(
                    """INSERT INTO seats(show_id, seat) VALUES (?, ?)
                       ON CONFLICT(show_id, seat) DO NOTHING""",
                    inventory,
                )
