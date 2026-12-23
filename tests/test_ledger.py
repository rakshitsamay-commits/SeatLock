"""Business invariants and storage failures, using real temporary SQLite files."""

import sqlite3
from contextlib import closing

import pytest

from app.database import Database, journal_mode
from app.models import Hold, WithToken
from app.services import Ledger

A1 = Hold(show_id=1, seat="A1")


def take(ledger):
    status, data = ledger.change("hold", A1, "first")
    assert status == 201
    return WithToken(**A1.model_dump(), token=data["token"])


def state(ledger):
    return ledger.seats(1)["seats"][0]["state"]


def test_cancel_and_rebook(ledger):
    held = take(ledger)
    assert state(ledger) == "HELD"
    release = ledger.change("cancel", held, "release")
    assert release == (200, {"seat": "A1", "show_id": 1, "state": "AVAILABLE"})
    assert state(ledger) == "AVAILABLE"
    assert ledger.change("hold", A1, "new")[0] == 201
    assert ledger.change("cancel", held, "release") == release
    assert ledger.change("cancel", held, "different")[0] == 409
    assert state(ledger) == "HELD"


def test_expiry_at_exact_deadline_and_stale_token(ledger, clock):
    old = take(ledger)
    clock.now += 9.75
    assert state(ledger) == "HELD"
    assert ledger.change("hold", A1, "rival")[0] == 409
    clock.now += 0.25
    assert state(ledger) == "AVAILABLE"
    assert ledger.change("confirm", old, "late")[0] == 409
    assert ledger.change("hold", A1, "rival")[0] == 409  # cached conflict
    code, data = ledger.change("hold", A1, "fresh")
    assert code == 201 and old.token != data["token"]
    assert ledger.change("confirm", old, "stale")[0] == 409
    assert ledger.change("cancel", old, "stale-cancel")[0] == 409
    current = WithToken(**A1.model_dump(), token=data["token"])
    assert ledger.change("confirm", current, "correct")[0] == 200
    clock.now += 500
    assert state(ledger) == "CONFIRMED"
    assert ledger.change("hold", A1, "after")[0] == 409


def test_key_is_bound_to_action_show_seat_and_token(ledger):
    held = take(ledger)
    assert ledger.change("hold", Hold(show_id=2, seat="A1"), "first")[0] == 409
    assert ledger.change("hold", Hold(show_id=1, seat="A2"), "first")[0] == 409
    assert ledger.change("confirm", held, "first")[0] == 409
    fake = WithToken(show_id=1, seat="A1", token="wrong")
    assert ledger.change("cancel", fake, "another")[0] == 409
    code, result = ledger.change("cancel", held, "another")
    assert code == 409 and "key" in result["detail"]
    assert state(ledger) == "HELD"


def test_independent_shows_and_token_scope(ledger):
    held = take(ledger)
    second = Hold(show_id=2, seat="A1")
    assert ledger.change("hold", second, "other")[0] == 201
    wrong = WithToken(**second.model_dump(), token=held.token)
    assert ledger.change("confirm", wrong, "wrong-show")[0] == 409
    assert ledger.change("confirm", held, "valid")[0] == 200
    assert ledger.seats(2)["seats"][0]["state"] == "HELD"


def test_restart_replays_booking_and_original_hold(ledger, clock, database):
    held = take(ledger)
    booking = ledger.change("confirm", held, "finish")
    assert booking[0] == 200 and booking[1]["booking_id"].startswith("SL-")
    clock.now += 100
    reopened = Database(database.path)
    reopened.initialize()
    restarted = Ledger(reopened, clock=clock)
    assert restarted.change("confirm", held, "finish") == booking
    assert restarted.change("confirm", held, "duplicate")[0] == 409
    code, replay = restarted.change("hold", A1, "first")
    assert code == 201 and replay["expires_at"] == 1010.25 and replay["token"] == held.token
    assert state(restarted) == "CONFIRMED"


@pytest.mark.parametrize("action", ["hold", "confirm", "cancel"])
def test_failed_reply_rolls_back_every_change(ledger, database, action):
    body = A1 if action == "hold" else take(ledger)
    before = state(ledger)
    with closing(database.connect()) as db:
        db.execute("""CREATE TRIGGER fail_reply BEFORE INSERT ON requests
                      BEGIN SELECT RAISE(ABORT, 'simulated fault'); END""")
        with pytest.raises(sqlite3.IntegrityError, match="simulated fault"):
            ledger.change(action, body, "fault")
        assert state(ledger) == before
        assert db.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == 0
        assert db.execute("SELECT * FROM requests WHERE request_id='fault'").fetchone() is None
        db.execute("DROP TRIGGER fail_reply")
    assert ledger.change(action, body, "fault")[0] in (200, 201)


def test_database_guards_and_journal(database):
    with closing(database.connect()) as db:
        assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert db.execute("PRAGMA journal_mode").fetchone()[0] == journal_mode(sqlite3.sqlite_version_info)
        assert db.execute("SELECT COUNT(*) FROM seats").fetchone()[0] == 450
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("INSERT INTO seats(show_id, seat) VALUES (999, 'A1')")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE seats SET expires_at=5 WHERE show_id=1 AND seat='A1'")
        db.execute("INSERT INTO bookings VALUES ('a',1,'A1',50)")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("INSERT INTO bookings VALUES ('b',1,'A1',60)")


@pytest.mark.parametrize("ttl", [0, -1, 1.5, True])
def test_invalid_duration(database, ttl):
    with pytest.raises(ValueError):
        Ledger(database, ttl=ttl)


def test_journal_version_boundaries():
    assert journal_mode((3, 50, 4)) == journal_mode((3, 51, 2)) == "delete"
    assert journal_mode((3, 50, 7)) == journal_mode((3, 44, 6)) == "wal"
    assert journal_mode((3, 51, 3)) == journal_mode((3, 52, 0)) == "wal"


def test_default_hold_deadline(database, clock):
    ledger = Ledger(database, clock=clock)
    _, data = ledger.change("hold", A1, "default")
    assert data["expires_at"] - clock.now == 120
