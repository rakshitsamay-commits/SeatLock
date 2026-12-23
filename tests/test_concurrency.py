from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier, Event

from app.models import Hold, WithToken

A1 = Hold(show_id=1, seat="A1")


def race(count, attempt):
    """Create all workers before releasing any of them."""
    gate = Barrier(count, timeout=30)

    def ready(i):
        gate.wait()
        return attempt(i)

    with ThreadPoolExecutor(max_workers=count) as pool:
        return list(pool.map(ready, range(count)))


def test_one_winner_out_of_100(ledger):
    results = race(100, lambda i: ledger.change("hold", A1, f"client-{i}"))
    codes = [code for code, _ in results]
    assert (codes.count(201), codes.count(409)) == (1, 99)
    winner = next(data for code, data in results if code == 201)
    body = WithToken(show_id=1, seat="A1", token=winner["token"])
    assert ledger.change("confirm", body, "checkout")[0] == 200
    assert ledger.seats(1)["seats"][0]["state"] == "CONFIRMED"


def test_different_seats_all_succeed(ledger):
    targets = [Hold(show_id=1, seat=row["seat"]) for row in ledger.seats(1)["seats"]]
    results = race(50, lambda i: ledger.change("hold", targets[i], str(i)))
    assert all(code == 201 for code, _ in results)
    assert len({data["token"] for _, data in results}) == 50


def test_concurrent_retries_create_one_booking(ledger, database):
    holds = race(20, lambda i: ledger.change("hold", A1, "same"))
    assert holds[0][0] == 201 and all(result == holds[0] for result in holds)
    body = WithToken(show_id=1, seat="A1", token=holds[0][1]["token"])
    replies = race(20, lambda i: ledger.change("confirm", body, "one-checkout"))
    assert replies[0][0] == 200 and all(result == replies[0] for result in replies)
    with closing(database.connect()) as db:
        assert db.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM requests").fetchone()[0] == 2


def test_waiters_see_expiration_after_lock(ledger, database, clock, monkeypatch):
    """Queue a rival and the old owner, then move time while both wait to write."""
    _, data = ledger.change("hold", A1, "first")
    owner = WithToken(show_id=1, seat="A1", token=data["token"])
    connect = database.connect
    waiting = Barrier(3, timeout=10)
    released = Event()

    def traced_connection():
        db = connect()

        def trace(sql):
            if sql == "BEGIN IMMEDIATE":
                waiting.wait()
                released.wait(timeout=10)

        db.set_trace_callback(trace)
        return db

    with ThreadPoolExecutor(2) as pool, closing(connect()) as blocker:
        blocker.execute("BEGIN IMMEDIATE")
        monkeypatch.setattr(database, "connect", traced_connection)
        rival = pool.submit(ledger.change, "hold", A1, "rival")
        late = pool.submit(ledger.change, "confirm", owner, "late")
        waiting.wait()
        clock.now = data["expires_at"]
        released.set()
        blocker.commit()
        assert rival.result()[0] == 201
        assert late.result()[0] == 409
