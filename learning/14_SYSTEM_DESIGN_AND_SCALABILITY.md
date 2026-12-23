# 14 · System design and scalability

**Goal** — Describe the current bottleneck, then propose one justified change at a time. Everything below the first section is a design discussion.

## Implemented today

One Uvicorn application, synchronous FastAPI routes and one local SQLite database are enough to demonstrate the conflict. The server stores decisions. The web page holds one private token in memory and polls every four seconds. Sales persist, and there are no user accounts or payment calls.

A writer can hold the write transaction only briefly, yet every writer waits for others. Even a losing request with a new key records its 409. Adding workers can increase waiting. A seat map uses one indexed show lookup plus the booking join. Its result can already be stale when displayed.

**Reasoning exercise.** Imagine the protected part of each write took exactly 10 ms. Serial execution alone would need about one second for a hundred writes. This is a thought experiment. The HTTP benchmark measures end-to-end latency and cannot isolate that 10 ms.

## Hypothetical changes, in order of need

1. **Measure.** Track request duration, time waiting to begin the transaction, time inside the transaction, 409s and 503s separately. Avoid logging tokens and private request bodies. A popular show can produce many expected 409s without an outage.
2. **Reduce unnecessary reads.** One thousand continuously active pages polling every four seconds would average 250 map reads per second. Pause hidden tabs or use conditional refresh. Revalidate on every write even if a cached map looks fresh.
3. **Address write contention.** A server database such as PostgreSQL supports row-level locking. In a future implementation one transaction could lock the seat row with `SELECT ... FOR UPDATE`, then check ownership and deadlines and save the booking. Different rows could progress together. The same hot seat must still have one winner. Keep uniqueness constraints and coordinate identical retry keys as well. [PostgreSQL row locks](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-ROWS)
4. **Add multiple application instances.** Route them to one shared authoritative transactional database. Separate copies of a SQLite file could each sell A1. Store the idempotency record centrally. Use one time authority and make migrations explicit.
5. **Handle real users.** Add authentication, authorize operations per customer, scope keys to that customer, limit abuse, protect the database and backups and define how long retries are valid. The current global key and plaintext response log are suitable only for private practice data.

```mermaid
flowchart LR
    C["Possible future clients"] --> L["Load balancer"]
    L --> A["API instance 1"]
    L --> B["API instance 2"]
    A --> D[("Shared transactional database")]
    B --> D
```

## Hypothetical payment flow

A database lock should never span a bank call. Record a pending payment attempt for a live hold and commit. Use a unique payment reference. Contact the provider outside the transaction. Verify a signed provider result, deduplicate it and start a short new transaction. Check amount, current hold and assignment before confirming.

A late payment after reassignment cannot displace the new owner. Record a refund or reconciliation obligation and make retries safe. A provider timeout can mean an unknown payment outcome. A reconciliation process must compare provider and local records. None of these payment features is in SeatLock.

## More trade-offs to defend

* **Single seat versus a group.** A group booking would need all seats checked together in one transaction, one shared deadline and an all-or-nothing cancellation rule. Row-locking designs should acquire locks in a consistent order.
* **Keeping history versus storage.** Deleting retry records too early lets delayed duplicates run again. Pick a documented retry window first, and consider separate retention for permanent booking references.
* **Demo times versus a calendar.** Real screenings need dates, time zones, sale cutoffs and conflict checks across running times.
* **Recovery versus simple restarts.** Test backups and restoration, disk faults and crash recovery independently. A restart test alone cannot establish disaster recovery.

**Interview exercise.** A theatre adds ten screens but most requests target a single premiere seat. Explain which bottlenecks a different database could remove and which conflicts are unavoidable. Identify the first two measurements you would ask for.

---

[Study plan](../PROJECT_STATUS.md) · [Project](../README.md) · [Next chapter →](15_INTERVIEW_PREPARATION.md)
