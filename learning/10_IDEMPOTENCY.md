# 10 · Idempotency

**Goal** — Distinguish retrying a decision from asking for a new one.

Imagine submitting a concrete delivery order and losing the acknowledgement. A second delivery would be expensive. A unique order reference lets the supplier look up what happened. In an API, idempotency means repeating the same intended operation has the same effect as doing it once. SeatLock additionally stores the original status and JSON body.

## Three different identifiers

| Identifier | Created by | Role | Example lifetime |
|---|---|---|---|
| Idempotency-Key | Client | Which operation am I retrying? | A record for the lifetime of this database |
| Hold token | Server | Which live hold may I confirm or cancel? | Until expiry, cancellation or confirmation |
| Booking ID | Server | Which confirmed sale is this? | Permanent receipt |

A random UUID makes a good key. The UI uses `crypto.randomUUID()`. The script uses `uuid4().hex`. The HTTP header accepts 1–128 characters, restricted to letters, digits, dots, underscores, colons and hyphens. Short predictable examples below are only for paper exercises.

## Trace a lost reply

```mermaid
sequenceDiagram
    participant C as Client
    participant L as Ledger
    participant D as Database
    C->>L: Hold with K1
    L->>D: Lock, check K1, write token T and deadline D1
    L->>D: Save 201 for K1 and commit
    L--xC: Reply lost
    C->>L: Repeat K1 and same body
    L->>D: Lock and find stored answer
    L-->>C: 201 with T and original D1
    C->>L: Confirm T with new K2
    L->>D: Clear hold, insert booking, record K2, commit
    L-->>C: 200 with booking ID
```

The fingerprint is a deterministic JSON string containing the action and validated fields, including a supplied token. Sorting dictionary keys means swapping the order of the JSON fields does not change the operation. This string is for comparison and contains private data.

```python
fingerprint = json.dumps([action, body.model_dump()], sort_keys=True)
```

`Ledger.change` looks up the key under the same writer transaction as the mutation. Two workers using the same key cannot both act on a missing record. A mismatch returns 409 and leaves the first record intact. An exact match returns history without `_apply`.

## Dry run

| Time | Input | Answer | Current seat after call |
|---|---|---|---|
| 1000 | K1 hold A1 | 201 T1, deadline 1120 | HELD by T1 |
| 1040 | K1 hold A1 | Same 201 and 1120 | HELD by T1 |
| 1041 | K1 hold A2 | 409 key reused | A1 unchanged |
| 1042 | K3 hold A1 | 409 occupied | HELD by T1 |
| 1120 | K3 hold A1 | Replay of 409 | AVAILABLE |
| 1121 | K4 hold A1 | 201 T2, deadline 1241 | HELD by T2 |
| 1122 | K1 hold A1 | Historical 201 T1, 1120 | Still HELD by T2 |

A current time header can change on replay. A hold response is historical evidence. Only a successful current-token mutation proves ownership at the decision time. A fresh GET reports public availability without revealing who owns the seat.

## Which errors count?

The transaction stores business outcomes 200, 201, 404 and 409 for new keys. Malformed input and validation failures never enter it. A transaction that rolls back writes no new result. A 503 or missing reply should be retried with the original key and body. Repeated failures deserve investigation.

**Limit.** Keys are global, records have no automatic cleanup and there is no user authentication. Someone with a matching key and request can retrieve a hold response. Keep keys, files and tokens private. A future deployment should scope keys to authenticated callers and define a retry window.

**Exercise.** Run the demo. Change the second hold to a new key in a practice copy. Predict the status and the assertion that will fail. Explain why a retry after a recorded conflict needs a fresh key for a new attempt.

---

[Study plan](../PROJECT_STATUS.md) · [Project](../README.md) · [Next chapter →](11_RESERVATION_EXPIRATION.md)
