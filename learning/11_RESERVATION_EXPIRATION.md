# 11 · Reservation expiration

**Goal** — Explain why the deadline is exclusive and why the user's computer cannot extend it.

A time-limited permit is valid only before the time printed on it. A guard can look at the permit on entry. Nobody needs to collect every expired paper at the exact second it expires.

## Two kinds of time

The backend records Unix seconds, a number measured from the UTC epoch. It uses `time.time` through an injected function. The deadline must mean the same thing after restart. It is a floating-point value so a hold at 1000.75 does not immediately lose 0.75 seconds through rounding.

The browser estimates server time from `server_time` on the seat map or `X-Server-Time` on a successful write. It adds elapsed time using `performance.now()` between updates. The display can lag due to network delays, tab throttling or a sleeping computer. Sending a confirm before the visible timer reaches zero cannot guarantee acceptance. The backend checks time after obtaining the writer slot.

| Server now | Stored deadline | Booking row | Query result |
|---:|---:|---|---|
| 1000.25 | NULL | absent | AVAILABLE |
| 1000.25 | 1120.25 | absent | HELD |
| 1120.249 | 1120.25 | absent | HELD |
| 1120.25 | 1120.25 | absent | AVAILABLE |
| 1120.26 | 1240.26 | absent | HELD by the next token |
| 1130 | NULL | present | CONFIRMED |

The same SQL expression is used for the map and the private transaction. An expired token can remain in storage. The next successful hold overwrites it. A cancellation or confirmation must first find a HELD state and then update exactly the row with the matching token.

## The subtle timing bug

Suppose an owner clicks confirm at 1119.95. Another writer commits at 1120.40. A program that sampled the clock before waiting might accept an expired token. SeatLock samples after `BEGIN IMMEDIATE` and the key lookup. The decision instant is that sample. A commit or reply can arrive later. A previously committed confirmation retried with its original key returns its receipt even after the former deadline.

## Reproduce without sleeping

```python
from app.models import Hold
from app.services import Ledger

# Reuse db from the chapter 05 lab, before cleanup.
now = 1000.25
ledger = Ledger(db, ttl=10, clock=lambda: now)
status, held = ledger.change("hold", Hold(show_id=1, seat="A1"), "lab")
print(held["expires_at"])            # 1010.25
now = held["expires_at"]
print(ledger.seats(1)["seats"][0])   # A1 is AVAILABLE
```

The test clock is a mutable object with a `__call__` method. Tests can advance its `now` field with no real delay. A separate concurrency test synchronizes two contenders at the start of the write transaction while a third connection owns the lock.

**Practice.** Set `$env:SEATLOCK_TTL="15"` in a new PowerShell terminal before launching Uvicorn. Hold a seat in one tab and watch a second tab. The map polls every four seconds. Close that terminal after the exercise or restore the setting to 120.

**Check yourself.** What if the host clock jumps backwards? A stored deadline can appear farther away. This local implementation assumes a reasonably stable server clock. A production design would need a consistent authoritative time source.

---

[Study plan](../PROJECT_STATUS.md) · [Project](../README.md) · [Next chapter →](12_COMPLETE_CODE_WALKTHROUGH.md)
