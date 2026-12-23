# 02 · Project overview

**Goal** — Explain the trip from a customer's click to a durable record, and identify which part decides ownership.

Imagine two counters at a cinema. Both screens have just displayed seat A1 in green. One attendant starts typing a booking. The other has no way to know this from the old display. Both must consult the same up-to-date ledger before promising the seat.

## The guarantee

For a given `(show_id, seat)` there can be at most one current hold and at most one confirmed booking. A confirmed seat stays sold. A customer can hold one seat per request. This demo has no account identity, so nothing prevents one person from making several requests.

```mermaid
flowchart LR
    UI["Browser · HTML, CSS, JS"] -->|HTTP| U["Uvicorn"]
    Client["Demo / HTTPX"] -->|HTTP| U
    U --> F["FastAPI routes + Pydantic"]
    F --> S["Ledger · decisions"]
    S --> D["Database.connect"]
    D --> DB[("SQLite file")]
    Tests["Pytest service tests"] --> S
```

Uvicorn listens on a port. FastAPI matches a method and path. Pydantic checks the input. The ledger checks the database, decides and records the result. Uvicorn carries the response back. The frontend displays what it learned and refreshes the map every four seconds.

## Life of a seat

```mermaid
stateDiagram-v2
    [*] --> AVAILABLE
    AVAILABLE --> HELD: successful hold
    HELD --> AVAILABLE: cancel with current token
    HELD --> AVAILABLE: deadline reached
    HELD --> CONFIRMED: confirm with current token
```

Selected is the browser's label for the active hold it owns. It adds no fourth database state. The stored facts are a token and deadline on the seat, plus a possible booking row. SQL computes the public state. A timeout changes that answer without needing a scheduled task.

| Step | Show 1, A1 | Show 2, A1 | What the client learns |
|---|---|---|---|
| Fresh database | AVAILABLE | AVAILABLE | Same label, separate inventory |
| Mira holds show 1 | HELD | AVAILABLE | Private token and deadline |
| Rohan tries show 1 | HELD | AVAILABLE | 409 |
| Rohan holds show 2 | HELD | HELD | A different token |
| Mira confirms | CONFIRMED | HELD | Booking ID |
| Rohan cancels | CONFIRMED | AVAILABLE | Immediate release |

## What changed since the original

The original ledger already put its key lookup, expiry decision, seat mutation and saved reply in one transaction. V2 preserves that ordering, expands seat identity to include a show, stores a permanent booking record and replaces the hand-written HTTP handler with typed routes. No migration or connection to the old file is needed.

## Lab

Run `.\.venv\Scripts\python.exe demo.py`. Predict the four status codes before reading them. Draw a box for each process and another for the database file. The demo server is a thread in the same process and HTTP still travels through a real loopback socket.

**Common mistake.** A green button is a snapshot. Another customer's POST can win before yours. Find the second check in `Ledger._apply`.

**Check yourself.** Which part can close without losing a confirmed booking? A browser or the server process can close. The committed database file must survive.

---

[Study plan](../PROJECT_STATUS.md) · [Project](../README.md) · [Next chapter →](03_HTTP_AND_REST_APIS.md)
