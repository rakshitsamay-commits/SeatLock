# SeatLock — Concurrent Seat Reservation and Booking System

Two customers can see the same empty cinema seat. Which one gets it? SeatLock makes that decision inside a SQLite transaction, gives the winner a temporary hold and records the reply so a lost connection cannot turn a retry into a second booking.

**Measured locally.** In one 100-client HTTP burst for a single seat, one request received a hold and 99 received conflicts. In a separate 100-client burst across distinct seats and shows, all 100 received holds. [Full measurements](results/verified.csv) · [Verification and seven-day plan](PROJECT_STATUS.md) · [Interview practice](learning/15_INTERVIEW_PREPARATION.md)

## Run in PowerShell

Use Python 3.13 on Windows for the tested setup. Run commands from the `SeatLock-v2` folder. The first two commands set up a local environment on a fresh copy. If it is already installed, run just the last command.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [the booking page](http://127.0.0.1:8000/) or [Swagger UI](http://127.0.0.1:8000/docs). The [OpenAPI JSON](http://127.0.0.1:8000/openapi.json) is local. Swagger's default browser assets may require internet. The booking page uses local assets. Press **Ctrl+C** in the server terminal to stop.

On macOS or Linux use `python3 -m venv .venv` and replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`. The verification here was on Windows.

| Setting | Default | How to change before starting Uvicorn |
|---|---|---|
| Database | `seatlock.db` in the working folder | `$env:SEATLOCK_DB="practice.db"` |
| Hold duration | 120 seconds | `$env:SEATLOCK_TTL="15"` for a short demo. Use a positive integer. |

Startup creates the tables and inserts missing sample rows. Reopening the same file preserves bookings. Use a **new filename** for a fresh practice inventory. Keep the original SeatLock database separate. V2 has a different schema and does not migrate old files.

## Three-minute demo

1. Open two tabs on the same movie and show. Choose C5 in the first tab. Its countdown starts immediately. Within a refresh interval the other tab should show C5 as held.
2. Cancel the reservation. Hold it again and confirm. Copy the booking ID. The seat now appears confirmed even after refreshing.
3. Switch to another screening. The same seat label has its own inventory. Try letting a hold expire. The backend decides availability even if the tab goes to sleep.
4. For a repeatable HTTP example, run the command below. It runs its own Uvicorn server against a throwaway file. Look for 201, 201, 409, 200 and a booking ID.

```powershell
.\.venv\Scripts\python.exe demo.py
```

The example cinema, titles, timings and rupee prices are fictional. There is no payment. A confirmation is permanent in the selected file. Keep the tab open during a hold. A reload loses its in-memory token.

## Features and architecture

* Three films, three fixed screenings per film, 50 seats per screening, with independent inventory.
* A dark, responsive seat map with a screen indicator, four-second polling, a reservation countdown and a booking receipt.
* Unpredictable hold tokens, persistent booking IDs, transactional cancellation and on-demand expiry.
* Retry keys for all mutations, strict request validation, generated API documentation and database-backed health checks.
* Pytest coverage of real SQLite files, threaded contention, failure injection and HTTP contracts. Separate HTTP benchmarking.

```mermaid
flowchart LR
    UI["HTML / CSS / vanilla JavaScript"] -->|HTTP| U["Uvicorn"]
    T["HTTPX demo and benchmark"] -->|HTTP| U
    U --> R["FastAPI routes and Pydantic"]
    R --> L["Ledger"]
    L -->|Python sqlite3 and parameterized SQL| DB[("SQLite")]
```

[main.py](app/main.py) creates the app. [routes.py](app/routes.py) and [models.py](app/models.py) define the HTTP boundary. [services.py](app/services.py) contains the decision logic. [database.py](app/database.py) owns the schema, connection settings and seeding. The [frontend](app/static/index.html) calls these same endpoints.

### Database schema

| Table | Identity and relationships | Purpose |
|---|---|---|
| `movies` | ID, unique title | Genre and duration |
| `shows` | ID, movie foreign key, unique screen and start pair | Screening and price. Indexed by movie and start time |
| `seats` | Primary key (show_id, seat), show foreign key, unique token | Hold token and expiry must be present or absent together |
| `bookings` | Booking ID, unique (show_id, seat) referencing inventory | One persistent sale per position with its confirmation time |
| `requests` | Global request key | Action and validated input fingerprint, status and original JSON body |

A left join checks for a booking first. Otherwise a deadline strictly later than the server's decision time gives HELD. All other seats are AVAILABLE. Expired values may stay in the row until the next hold replaces them. There is no background worker. [Relationship diagram and constraints](learning/06_DATABASE_SCHEMA.md)

### Why two customers cannot both win

Each change opens a private connection with foreign keys enabled and starts `BEGIN IMMEDIATE` before reading either the key or seat. A waiting writer checks the previous writer's committed result. A valid confirmation clears the matching live token and inserts the sale. A unique database constraint independently prevents two sales for one position. The new retry record commits in the same transaction. An exception rolls back all changes.

SQLite allows one writer per database file, including writes to separate seats. The transaction ends before the customer thinks about checkout. The temporary hold is a stored deadline. The default SQLite wait is 20 seconds. Operational failures, including lock timeout, return 503. [SQLite transaction behavior](https://www.sqlite.org/lang_transaction.html)

The app uses WAL on SQLite 3.51.3+ and patched 3.50.7+ or 3.44.6+ maintenance branches. Older or unrecognized builds use DELETE rollback journaling because of the documented WAL-reset issue. WAL improves reader and writer overlap while retaining a single writer. [SQLite WAL notes](https://www.sqlite.org/wal.html#the_wal_reset_bug)

## HTTP contract

Use `Content-Type: application/json` and a random `Idempotency-Key` header on every POST. The header accepts 1–128 letters, digits, underscores, periods, colons or hyphens. Generate a different key for each new action.

| Method and route | Input | Success |
|---|---|---|
| GET `/health` | None | 200, database read and configured hold seconds |
| GET `/movies` | None | 200, movie catalogue |
| GET `/shows` | Optional `?movie_id=1` | 200, show IDs, times, screens and prices |
| GET `/shows/{show_id}/seats` | Positive show ID | 200, show ID, server time and public seat states only |
| POST `/reservations/hold` | `{"show_id":1,"seat":"A1"}` | 201, position, HELD, token and `expires_at` in Unix seconds |
| POST `/reservations/confirm` | Position plus `token` | 200, position, CONFIRMED and booking ID |
| POST `/reservations/cancel` | Position plus `token` | 200, position and AVAILABLE |

An error includes a `detail` message. Malformed JSON gives 400. An unknown seat or show gives 404. A busy seat, invalid or stale token, or mismatched key gives 409. Invalid fields or a missing header give 422. Database unavailability gives 503. Use the same key and body when retrying an uncertain result.

### Try a hold and release

With Uvicorn running, use a second PowerShell terminal. Choose an available seat. The commands keep the token in a variable and cancel the hold.

```powershell
$base = "http://127.0.0.1:8000/reservations"
$position = @{show_id=1; seat="A1"}
$headers = @{"Idempotency-Key"=[guid]::NewGuid().ToString()}
$held = Invoke-RestMethod -Method Post -Uri "$base/hold" -Headers $headers -ContentType "application/json" -Body ($position | ConvertTo-Json)
$position["token"] = $held.token
$headers["Idempotency-Key"] = [guid]::NewGuid().ToString()
Invoke-RestMethod -Method Post -Uri "$base/cancel" -Headers $headers -ContentType "application/json" -Body ($position | ConvertTo-Json)
```

### Retry semantics

* An exact retry returns the recorded status and JSON, including the original deadline or booking ID. Current server time is a separate response header on success. A replay creates no new hold and never extends one.
* A different action, show, seat or supplied token under an existing key returns 409. The old record remains intact.
* New keys record successful outcomes and business errors 404 and 409. An occupied-seat conflict stays a conflict on replay even after expiry. Use a fresh key to try again. Input validation and rolled-back transactions create no record.
* Keys and stored responses are private. The demo has no user authentication. Someone who knows a hold key and matching body can replay the original token. Keep the server on loopback and exclude database files from source control.

## Tests and actual HTTP measurements

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest tests/test_concurrency.py -v
.\.venv\Scripts\python.exe -m benchmarks.run
```

The suite passed **25 tests**. Direct concurrency tests release up to 100 worker threads against separate SQLite connections. HTTP tests and benchmarks use HTTPX and real loopback Uvicorn servers. All run on temporary files without touching `seatlock.db`.

If you activate the environment first, `pytest -q` also works from this folder. [pytest.ini](pytest.ini) tells Pytest where to find the application and tests.

The table reports the [final run](results/verified.csv) on Windows, Python 3.13.7 and SQLite 3.50.4 in DELETE mode. The [earlier run](results/benchmark.csv) is also retained. New runs write timestamped CSV files under `results/`.

| Workload | Clients | Requests | 201 | 409 | Unexpected | Mean ms | Median ms | P95 ms | Req/s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| same | 10 | 10 | 1 | 9 | 0 | 114.75 | 101.5 | 226.3 | 43.61 |
| same | 25 | 25 | 1 | 24 | 0 | 281.69 | 205.46 | 811.29 | 27.31 |
| same | 50 | 50 | 1 | 49 | 0 | 655.91 | 412.72 | 1892.52 | 23.73 |
| same | 100 | 100 | 1 | 99 | 0 | 994.88 | 696.41 | 2765.95 | 30.33 |
| distributed | 10 | 10 | 10 | 0 | 0 | 91.86 | 89.58 | 171.23 | 57.96 |
| distributed | 25 | 25 | 25 | 0 | 0 | 468.83 | 337.29 | 1248.08 | 18.29 |
| distributed | 50 | 50 | 50 | 0 | 0 | 717.96 | 446.42 | 2508.77 | 18.32 |
| distributed | 100 | 100 | 100 | 0 | 0 | 1108.12 | 855.64 | 2432.07 | 33.75 |

One thread per client issues one hold after a barrier. Each row uses a fresh file and server. The same-seat workload targets show 1, A1 with distinct keys. The distributed workload cycles through shows using distinct positions. Setup and warm-up reads are outside timing. P95 uses nearest rank. Throughput includes all responses, including expected 409s.

These are short local bursts with client and server sharing a process and machine. They include HTTP overhead, scheduling and lock waits. They cannot predict sustained remote capacity. [Testing method and limitations](learning/13_TESTING_AND_BENCHMARKS.md)

## Scope and next steps

This is a local, single-seat learning project. The programme has no calendar, sale cutoff or management UI. There are no accounts, payments, confirmed-ticket refunds or group purchases. Keys and responses remain in the local file indefinitely. Polling can briefly show stale data. There is no production deployment.

Possible extensions include authenticated ownership, bounded retry retention, dated shows, multi-seat atomicity, operational monitoring and a server database if measured write contention warrants it. The [design chapter](learning/14_SYSTEM_DESIGN_AND_SCALABILITY.md) separates these possibilities from current behavior.

## Study and authorship

Start with [Python prerequisites](learning/01_PYTHON_PREREQUISITES.md), then use the [seven-day study plan](PROJECT_STATUS.md) and [function walkthrough](learning/12_COMPLETE_CODE_WALKTHROUGH.md). [Résumé suggestions](RESUME_BULLETS.md) use measured outcomes only.

SeatLock v2 is an AI-assisted upgrade of an existing Python and SQLite project. It adapts the original transaction ordering, injectable clock, retry log and concurrency tests. AI assisted with implementation, testing, original fictional movie artwork and documentation. Personal contributions should be described according to the changes and experiments actually completed.
