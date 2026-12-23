# 06 · Database schema

**Goal** — Sketch the five tables from memory and explain the rule each key enforces. Read [the actual schema](../app/database.py) beside the diagram.

```mermaid
erDiagram
    movies ||--o{ shows : schedules
    shows ||--o{ seats : contains
    seats ||--o| bookings : sold_as
    movies {
        INTEGER id PK
        TEXT title UK
        TEXT genre
        INTEGER minutes
    }
    shows {
        INTEGER id PK
        INTEGER movie_id FK
        INTEGER screen
        TEXT starts_at
        INTEGER price_inr
    }
    seats {
        INTEGER show_id PK,FK
        TEXT seat PK
        TEXT token UK
        REAL expires_at
    }
    bookings {
        TEXT booking_id PK
        INTEGER show_id FK
        TEXT seat FK
        REAL confirmed_at
    }
    requests {
        TEXT request_id PK
        TEXT fingerprint
        INTEGER status
        TEXT response
    }
```

The symbols at a line's ends represent quantities. One seat can have zero or one booking. The booking foreign key is a **pair**, `(show_id, seat)`. Those columns also form a unique pair in bookings. `requests` has no foreign key because even a request for a nonexistent seat can receive a recorded 404.

## Follow C5

Consider `movies(2, Redline, Action, 126)`, `shows(5, 2, 2, 16:00, 270)` and seat `(5, C5)`. The price is whole rupees. The fixed programme has no date. Screen and start time must be unique together. This only prevents exact collisions. Detecting overlapping run times would need further logic.

| Fact | Protection | What would go wrong without it? |
|---|---|---|
| Inventory exists once per show and label | Composite primary key | Two physical rows could both issue holds |
| Hold has both token and deadline or neither | CHECK on two null tests | A permanent hold could be created accidentally |
| A token belongs to one stored seat | UNIQUE, many NULLs allowed | One identifier could appear on multiple seats |
| Bookings refer to inventory | Composite foreign key | Sale of a made-up seat |
| One permanent sale per seat and show | UNIQUE pair in bookings | Duplicate sales under different booking IDs |
| One stored outcome per key | requests primary key | Ambiguous retry result |

Every new connection enables foreign keys before a transaction starts. SQLite requires enabling enforcement per connection. [SQLite foreign keys](https://www.sqlite.org/foreignkeys.html#fk_enable)

## Derive state from facts

```sql
CASE WHEN b.booking_id IS NOT NULL THEN 'CONFIRMED'
     WHEN s.expires_at > ? THEN 'HELD'
     ELSE 'AVAILABLE' END
```

A confirmed booking wins. An absent deadline cannot satisfy the comparison. Expiry needs no update. The service always clears a hold when creating a booking. The schema alone cannot stop someone editing raw tables from assigning a token to a seat with a booking. Keep writes inside the ledger.

## Index lab

```sql
EXPLAIN QUERY PLAN
SELECT * FROM shows WHERE movie_id=2 ORDER BY starts_at;

EXPLAIN QUERY PLAN
SELECT * FROM seats WHERE show_id=5 AND seat='C5';
```

Use `conn.execute` from chapter 05 and print each row as a tuple. Look for `shows_by_movie` and a primary-key index. Many UNIQUE and primary-key constraints already provide indexes. A second identical index would add write cost. SQLite may choose a scan on small data.

**Check yourself.** Why avoid an index on every deadline? This app reads the inventory for one show or one specific seat. There is no global scan to purge expired holds.

---

[Study plan](../PROJECT_STATUS.md) · [Project](../README.md) · [Next chapter →](07_ACID_PROPERTIES.md)
