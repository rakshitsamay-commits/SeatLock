# 07 · ACID properties

**Goal** — Use one failed confirmation to explain four database guarantees without memorizing a slogan.

Imagine recording a sale in a seat register and issuing a numbered receipt. If you could change only the register, the buyer might have no proof. If you could issue only the receipt, another buyer might be sold the seat. A transaction groups related work into one decision.

## Confirmation dry run

Assume show 1, A1 has token T and deadline 1120.25. The server decides at 1050. The table shows what the **writer** sees. Other connections cannot see this partly finished sale.

| Step | seats token / deadline | bookings for A1 | requests for confirm key |
|---|---|---|---|
| Before | T / 1120.25 | none | none |
| Clear matching hold | NULL / NULL | none | none |
| Insert booking | NULL / NULL | SL-example | none |
| Insert response | NULL / NULL | SL-example | 200 with SL-example |
| Commit | NULL / NULL | SL-example | same 200 |
| Alternative if response insert fails before commit | T / 1120.25 | none | none |

The old hold's own request row stays untouched throughout. The rollback branch restores the original deadline. Time may still pass while a failure is handled.

## Separate the four ideas

**Atomicity** means all the writes commit together or all are undone. In `test_failed_reply_rolls_back_every_change` a temporary trigger forces an error on the last insert. The cleared token and new booking must both roll back.

**Consistency** means valid application rules hold across a committed transition. SQLite checks the seat foreign key, unique sale and paired token fields. Code checks current time and ownership. An atomic transaction containing incorrect business logic can still produce a bad result.

**Isolation** means concurrent operations cannot observe the writer halfway through these steps. SeatLock takes the writer position before making the decision. A second writer must wait or time out. A reader may still be looking at an older committed snapshot.

**Durability** means committed data is designed to survive reopening the file. SQLite uses a journal or WAL to recover. This depends on working storage and synchronization settings. The restart test checks a real reopen. It does not simulate pulling power or losing the disk.

## Three crash points

```mermaid
flowchart LR
    A["BEGIN"] --> B["Clear hold + insert booking"]
    B --> C["Insert retry record"]
    C --> D["COMMIT"]
    D --> E["Send HTTP response"]
```

* Before commit, uncommitted work is rolled back or recovered on reopening.
* During commit, recovery determines whether the transaction made it. The client can retry the same key.
* After commit but before the reply, a retry finds the recorded result and returns its booking ID.

## Lab

Run `.\.venv\Scripts\python.exe -m pytest -q -k failed_reply`. Open [test_ledger.py](../tests/test_ledger.py) and locate the three separate assertions after the simulated failure. For each, predict the bug that would escape if that assertion disappeared.

**Check yourself.** Does a lost response imply rollback? No. HTTP delivery happens after the database decision. This is why chapter 10 is needed even with ACID.

---

[Study plan](../PROJECT_STATUS.md) · [Project](../README.md) · [Next chapter →](08_TRANSACTIONS_AND_LOCKING.md)
