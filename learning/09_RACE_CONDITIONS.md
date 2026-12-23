# 09 · Race conditions

**Goal** — Produce a counterexample to an unsafe design and defend the working one using a timeline.

A race condition occurs when correctness depends on which concurrent operation gets to a step first. Two customers can both read a free seat. The important question is whether both can receive different successful holds for it.

## An unsafe interleaving

| Time | Client A | Client B |
|---|---|---|
| 1 | Reads AVAILABLE in a finished GET | |
| 2 | | Reads AVAILABLE |
| 3 | Unconditional write of token T1, reports success | |
| 4 | | Unconditional write of T2, reports success |

Even if SQLite performs these two UPDATEs one after the other, both clients were promised the seat. The stale decisions were made outside the protected region. Serial writes by themselves cannot fix that bug.

## The real interleaving

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant W1 as Worker 1
    participant W2 as Worker 2
    participant DB as SQLite
    A->>W1: Hold A1 with key K1
    B->>W2: Hold A1 with key K2
    W1->>DB: BEGIN IMMEDIATE
    W2->>DB: BEGIN IMMEDIATE
    Note over W2,DB: Second writer waits
    W1->>DB: Check K1, read AVAILABLE, store hold and 201
    W1->>DB: COMMIT
    W1-->>A: 201 with token
    DB-->>W2: Write transaction begins
    W2->>DB: Check K2, read HELD, store 409 and commit
    W2-->>B: 409
```

The winning customer is unspecified. Arrival order, thread start order and commit order can differ. The expected outcome assumes an initially free seat, distinct valid keys, a hold lasting through the burst and no timeout or fault. If the first hold expires during the burst, a later success can be correct.

## Six experiments in the repository

| Scenario | Evidence | Key assertion |
|---|---|---|
| 100 contenders for A1 | `test_one_winner_out_of_100` | One 201, 99 conflicts and the winner can confirm |
| 50 distinct seats | `test_different_seats_all_succeed` | All succeed with distinct tokens |
| Expiration during contention | `test_waiters_see_expiration_after_lock` | Old owner loses, rival wins |
| Repeated confirmation | `test_concurrent_retries_create_one_booking` | Identical answers, one booking row |
| Reassigned seat | `test_expiry_at_exact_deadline_and_stale_token` | Old token cannot confirm or cancel the new hold |
| Failure before storing response | `test_failed_reply_rolls_back_every_change` | No partial mutation or cached reply |

The first four are in [test_concurrency.py](../tests/test_concurrency.py). The last two are in [test_ledger.py](../tests/test_ledger.py). The barrier releases prepared contenders together. It does not force their SQL instructions to occur at the same instant.

## Think like a reviewer

Explain why each item is insufficient alone. Disabling buttons does nothing for a second browser. A process-local lock misses another process. A unique booking constraint protects permanent sales but cannot alone protect the temporary promises above. A token needs a matching live hold, so knowing an old value is insufficient.

**Lab.** Sketch two orderings of confirm versus cancel on the same live hold with different keys. In each ordering the first committed decision wins. Write a two-worker test and assert one 200 and one 409. Then check the final state against the successful action.

---

[Study plan](../PROJECT_STATUS.md) · [Project](../README.md) · [Next chapter →](10_IDEMPOTENCY.md)
