# 12 · Complete code walkthrough

**Goal** — Draw the call graph, then step through a request without looking at the graph. Read files in the order below. Names are stable landmarks even if you add lines.

## 1. Launch and storage

In [app/main.py](../app/main.py), `app = create_app()` constructs an application. The factory accepts a path, duration, clock and SQLite timeout. Explicit values allow isolated tests. By default the path comes from `SEATLOCK_DB` or `seatlock.db` relative to the working directory. Duration comes from `SEATLOCK_TTL` or 120. The factory creates a `Database` and a `Ledger` and passes the latter into the router.

`lifespan` runs initialization during server startup. `home` returns `index.html`. The `/static` mount serves CSS, JavaScript, icon and artwork from a directory next to the module. `invalid_input` turns broken JSON into 400 and other request failures into 422, returning the first error without echoing the supplied value. `unavailable` converts SQLite operational errors to 503 and suggests a one-second retry delay.

In [app/database.py](../app/database.py), `SCHEMA` is fixed SQL. `MOVIES` and `SHOWS` are the demo programme.

| Function | Read it for |
|---|---|
| `journal_mode` | Choosing WAL on known patched branches, DELETE on older builds |
| `Database.__init__` | Retaining a path and timeout, with no shared connection |
| `Database.connect` | Separate connections, named columns via `sqlite3.Row`, explicit BEGIN and foreign keys |
| `Database.initialize` | Journal selection, schema creation, transaction for seed rows, 9 × 5 × 10 positions |

Startup uses targeted `ON CONFLICT ... DO NOTHING` clauses. On restart an existing seat retains its token and a booking retains its ID. Editing a seed tuple will not update an existing row. Use a new file for sample data experiments.

## 2. Request and response boundaries

In [app/models.py](../app/models.py), `Hold` accepts a strict positive ID within SQLite's integer range and an uppercase seat label with a one- or two-digit positive number. Extra fields are forbidden. `WithToken` also requires a short URL-safe token. An invented but well-formed token can pass that parser and still fail in SQL.

`Movie` and `Show` describe catalogue data. `Seat` and `SeatMap` define the public snapshot. `Held` contains a private token and deadline. `Booking` contains a booking ID. `Released` represents cancellation. `Error` describes the single detail string in error responses.

In [app/routes.py](../app/routes.py), `make_router` registers seven functions that share the supplied ledger. `Key` describes the required header. The response definitions also feed Swagger.

| Handler | Role |
|---|---|
| `health` | Actually read the shows table, then return status and configured duration |
| `movies` | Ask `Ledger.movies` for rows in ID order |
| `shows` | Pass an optional movie filter to `Ledger.shows`, yielding an empty list if none match |
| `seats` | Validate the path ID, ask `Ledger.seats` for a public snapshot and return 404 if missing |
| `hold` | Pass a validated Hold to `change` with action hold |
| `confirm` | Pass a validated WithToken to `change` with action confirm |
| `cancel` | Pass a validated WithToken to `change` with action cancel |
| `reply` | Translate the returned pair into a success or HTTP exception after the database exits. Add no-store and current server time to successes |

## 3. The transaction, line by line in execution order

Open [app/services.py](../app/services.py). `Ledger.__init__` checks that the duration is a positive integer, rejecting booleans too. It stores settings and a callable clock. `movies` and `shows` run SELECTs and convert named rows to dictionaries. `seats` evaluates `SEAT_QUERY` at one instant, sorts labels naturally and returns public fields. A missing inventory means a missing show under the seed invariant.

Trace a POST for `{"show_id":5,"seat":"C5"}` with key K1 at time 1000.

1. `change` creates the fingerprint from action and validated fields.
2. It opens a connection and starts `BEGIN IMMEDIATE`. No other writer can slip between this decision and its commit.
3. It checks `requests`. A matching fingerprint returns the recorded status and decoded JSON. A different fingerprint returns 409. Neither path executes `_apply`.
4. A new key samples time. `_apply` binds the time, show and seat to the shared query. A missing row prompts one more query to distinguish a missing show from a missing seat.
5. For a hold, any non-AVAILABLE state gives 409. Otherwise generate 24 random bytes encoded as a URL-safe token. Set the token and deadline to T1 and 1120. Return 201 plus the private body.
6. Back in `change` insert K1, the fingerprint, status and JSON body. The connection context commits. If any statement fails, the exception causes rollback.
7. `reply` supplies the HTTP result. FastAPI serializes it against the declared model.
8. On confirmation use K2, the same position and T1. `_apply` checks HELD, clears the matching row and checks `rowcount`. Zero means wrong token. For a valid cancellation it returns 200 here. For a valid confirmation it inserts a booking with a random SL-prefixed identifier and decision time. This runs in the same transaction as saving the new reply.

```mermaid
sequenceDiagram
    participant UI as Browser
    participant R as FastAPI
    participant L as Ledger
    participant S as SQLite
    UI->>R: POST confirm, K2, C5, T1
    R->>L: change with validated fields
    L->>S: BEGIN IMMEDIATE and lookup K2
    alt Matching replay
        S-->>L: Prior response
    else New valid confirmation
        L->>S: Check state and clear matching hold
        L->>S: Insert booking and request result
    end
    L->>S: COMMIT
    L-->>R: Status and data
    R-->>UI: Booking ID
```

## 4. Keep a paper database

Assume a new 120-second ledger. The labels T1–T3 and B1 below stand for generated values. Each row begins where the preceding row ended. All refer to show 5, C5.

| Time and action | Before | Stored token and deadline after | Booking after | New request record |
|---|---|---|---|---|
| 1000 hold K1 | Free | T1, 1120 | none | K1, 201 |
| 1005 rival K2 | Held | T1, 1120 | none | K2, 409 |
| 1006 cancel K3 with T1 | Held | NULL, NULL | none | K3, 200 |
| 1010 hold K4 | Free | T2, 1130 | none | K4, 201 |
| 1130 GET | Expired | T2, 1130 | none | none |
| 1131 hold K5 | Free | T3, 1251 | none | K5, 201 |
| 1135 confirm K6 with T2 | Held | T3, 1251 | none | K6, 409 |
| 1140 confirm K7 with T3 | Held | NULL, NULL | B1 | K7, 200 |
| 1141 repeat K7 | Sold | NULL, NULL | B1 | none, original 200 |

## 5. Browser and helpers

Read [script.js](../app/static/script.js) beside [index.html](../app/static/index.html).

* `$` finds elements by ID. `warn` manages the error banner. `get` fetches uncached catalogue and map data. `timeLabel` converts a 24-hour time for display.
* `start` loads health, films and shows, builds movie buttons and starts timers. `chooseMovie` filters times. `chooseShow` clears old positions and asks for the new map.
* `refresh` ignores stale responses with a revision number, checks the public state and re-estimates server time. `paint` synchronizes controls, summary and receipt. `drawSeats` creates or updates each seat button, preserving keyboard focus on repeat reads.
* `submit` makes one key and saves the body in memory. `sendPending` submits it, displays the result or keeps the same operation for a manual retry on network or server failure. The current tab alone remembers the private token. `countdown` estimates remaining time and refreshes after expiry. A pending confirmation must resolve before the browser discards its outcome.
* [demo.py](../demo.py) uses `demonstrate` and its small `post` helper to simulate a retry and rival. [server.py](../benchmarks/server.py) provides `live_client`, which binds a free local port, starts Uvicorn, waits for readiness and closes resources. Chapter 13 covers the tests and benchmark functions.

**Practice.** Set breakpoints at `change`, the token-matching UPDATE and the requests INSERT. Trace cancel and confirm in separate runs. Which statements run when a client replays a successful confirmation? Only the new transaction and retry lookup are needed before returning the saved response.

---

[Study plan](../PROJECT_STATUS.md) · [Project](../README.md) · [Next chapter →](13_TESTING_AND_BENCHMARKS.md)
