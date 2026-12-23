# 05 · SQL and databases

**Goal** — Read a query as a sequence of operations and run safe experiments. SQL describes the result you want. SQLite is the library that stores the rows and executes those statements.

A table resembles a register with named columns. A row represents one fact. A primary key identifies it. A foreign key links it to another row. An index is a maintained search structure, like a drawing register organized by sheet number. It saves some scans but costs space and extra updates on writes.

## Practice on an isolated file

Start the project Python prompt from the project root. Use this scratch database for the SQL labs. The directory lives until you call `tmp.cleanup()` or leave the interpreter.

```python
from tempfile import TemporaryDirectory
from pathlib import Path
from app.database import Database

tmp = TemporaryDirectory()
db = Database(Path(tmp.name) / "lab.db")
db.initialize()
conn = db.connect()
print(conn.execute("SELECT COUNT(*) FROM seats").fetchone()[0])  # 450
```

```python
sql = """SELECT m.title, s.starts_at, s.price_inr
         FROM shows s JOIN movies m ON m.id = s.movie_id
         WHERE s.movie_id = ? ORDER BY s.starts_at"""
for row in conn.execute(sql, (1,)):
    print(dict(row))
```

1. Start with shows and match each to a movie by ID. The aliases `s` and `m` keep columns unambiguous.
2. Keep movie 1. Return only title, local time and price.
3. Sort the zero-padded times. Expect 11:30, 15:15 and 19:30.

`(1,)` is a one-item tuple. The comma matters. `?` binds a value separately from the SQL text. Avoid interpolating a user-provided string into SQL. SeatLock concatenates only fixed SQL fragments while binding data. [Python sqlite3 parameter binding](https://docs.python.org/3/library/sqlite3.html#how-to-use-placeholders-to-bind-values-in-sql-queries)

## Change a row and undo it

```python
q = "SELECT token, expires_at FROM seats WHERE show_id=? AND seat=?"
args = (1, "A1")
print(tuple(conn.execute(q, args).fetchone()))  # (None, None)
conn.execute("BEGIN IMMEDIATE")
conn.execute("UPDATE seats SET token=?, expires_at=? WHERE show_id=? AND seat=?",
             ("practice", 1120.25, *args))
print(tuple(conn.execute(q, args).fetchone()))  # ('practice', 1120.25)
conn.rollback()
print(tuple(conn.execute(q, args).fetchone()))  # (None, None)
conn.close()
tmp.cleanup()
```

`SELECT` reads. `INSERT` adds. `UPDATE` changes matching rows. `DELETE` removes them. An omitted `WHERE` can change every row. First run a SELECT with the same predicate and inspect the count.

## Join exercise

Compare a regular `JOIN` with a `LEFT JOIN` between seats and bookings in [services.py](../app/services.py). A regular inner join drops seats without bookings. A left join preserves every seat and supplies SQL `NULL` for missing booking fields. Use `IS NULL` to test for missing values.

**Check yourself.** Why join on two columns? A1 appears nine times. Matching only its label could make one sale appear to block other shows.

---

[Study plan](../PROJECT_STATUS.md) · [Project](../README.md) · [Next chapter →](06_DATABASE_SCHEMA.md)
