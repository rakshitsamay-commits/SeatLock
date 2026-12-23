# 08 · Transactions and locking

**Goal** — Explain precisely what `BEGIN IMMEDIATE` serializes, when waiting happens and why two unrelated seats can slow one another down.

A shared site register has one authorized pen. Many people can consult the published pages, but only the person with the pen can issue a new revision. SQLite coordinates writes to one database file. Individual rows do not have separate writer locks.

## Follow the two context managers

```python
with closing(self.database.connect()) as db, db:
    db.execute("BEGIN IMMEDIATE")
    # Read retry record, decide using current time, save the reply.
    return status, result
```

1. Open a new connection in the current worker. `isolation_level=None` leaves transaction start under explicit SQL control with the driver's legacy transaction handling.
2. Request write access immediately. The default SeatLock connection timeout is 20 seconds. Another writer may cause a wait or a busy error.
3. Only after that succeeds, look up the key. A fresh request then samples the clock and evaluates the seat.
4. On normal exit the inner `with db` commits any open transaction. An exception rolls back. A return runs these exits before the caller receives the pair.
5. The outer `closing` closes the connection. No SQLite lock is held while the customer chooses whether to confirm. The two-minute hold is stored data.

With a deferred transaction, a SELECT can begin as a reader. Upgrading later under contention can fail. Acquiring write access first makes the read-decide-write ordering explicit. `IMMEDIATE` describes when the write transaction starts. It does not mean a response is instant. [SQLite transaction modes](https://www.sqlite.org/lang_transaction.html)

## Why one writer?

SQLite coordinates updates to pages in a single database file. In rollback mode, changes need a coordinated journal of prior page contents. In WAL mode, committed page changes go into a shared write-ahead log. A single writer at a time gives a definite change order even if the requested rows differ. The file's locking protocol enforces it across connections. A Python mutex in one process would have narrower scope.

| Mode | Reader behavior | Writer behavior |
|---|---|---|
| DELETE rollback journal | Readers can coexist with a reserved writer, but readers and commits may block each other | One writer, old pages journaled before overwrite |
| WAL | Readers usually keep reading their committed snapshot while writes append | One writer appends, a checkpoint later copies pages to the main file |

WAL needs supporting files and same-host coordination. Do not copy just the main file of a live WAL database. [SQLite WAL and checkpointing](https://www.sqlite.org/wal.html)

## Which one is running?

`journal_mode` in [database.py](../app/database.py) selects WAL for SQLite 3.51.3 or later and the fixed 3.50.7+ and 3.44.6+ maintenance branches. It conservatively uses DELETE otherwise. SQLite describes a rare concurrent checkpoint and write problem in older builds. The measured runtime here is 3.50.4, so both benchmarks used DELETE. The new connection's foreign keys are independent of this decision. [SQLite WAL-reset notes](https://www.sqlite.org/wal.html#the_wal_reset_bug)

In the chapter 05 scratch session, run the following before cleanup.

```python
import sqlite3
print(sqlite3.sqlite_version)
print(conn.execute("PRAGMA journal_mode").fetchone()[0])
print(conn.execute("PRAGMA foreign_keys").fetchone()[0])
```

## Two-connection exercise

```python
other = Database(db.path, timeout=0.05).connect()
conn.execute("BEGIN IMMEDIATE")
try:
    other.execute("BEGIN IMMEDIATE")
except sqlite3.OperationalError as exc:
    print(exc)
finally:
    conn.rollback()
    other.close()
```

The second connection is blocked even without a seat update. The HTTP equivalent is `test_lock_timeout_can_be_retried`. SeatLock maps SQLite operational errors to 503. A persistent bad path or damaged setup needs investigation beyond retrying.

**Check yourself.** Would WAL let A1 and E10 be written in parallel? No. It primarily improves reader and writer overlap. Short transactions matter in either mode.

---

[Study plan](../PROJECT_STATUS.md) · [Project](../README.md) · [Next chapter →](09_RACE_CONDITIONS.md)
