# 15 · Interview preparation

Use these as prompts to practise aloud. Describe the AI-assisted upgrade openly. Separate what you have studied and changed yourself from what is in the supplied implementation. Do not claim personal debugging stories or independent authorship without that experience.

## A 30-second explanation

SeatLock is a movie reservation system that answers a concurrency question. If a hundred people click the same seat, who gets it? A FastAPI endpoint starts a SQLite write transaction, checks the seat and records a short hold with a private token. Confirmation creates a unique booking. Retry keys recover lost responses. In a local HTTP burst with 100 clients, one request obtained the seat and the other 99 received conflicts.

## A two-minute explanation

The project models three movies, each with three shows and 50 seats per show. Two customers can see the same available seat before either clicks. The page therefore treats the seat map as a snapshot. The server makes the final decision.

Every change gets a separate SQLite connection. A BEGIN IMMEDIATE transaction obtains the database's single writer position before the service reads a retry key or checks a seat. For a new hold, the service checks the current booking and deadline, generates a random token and records a two-minute deadline. A live token is needed to confirm or cancel. An expired hold can be overwritten, and the old token cannot authorize the replacement.

Suppose the server confirms a sale and the reply gets lost. It committed a copy of the response with the seat mutation and booking. Repeating the same request with the same key returns the original booking ID. Reusing a key with different inputs gives a conflict.

The tests cover simultaneous callers, rollback after a simulated failure, a restart and expiry using a controlled clock. A separate HTTP benchmark exercises a real Uvicorn server. At 100 clients the same-seat case produced one success and 99 conflicts. All 100 distinct targets succeeded. Those are local bursts. Different seats still share the same writer, so sustained write traffic would be a reason to investigate a database with finer-grained concurrency. The implementation is an AI-assisted learning project with no real payments or accounts.

## Technical explanation for a whiteboard

Draw the browser, Uvicorn, a route, the ledger and SQLite. Draw `seats(show_id, seat, token, expires_at)` and `bookings(booking_id, show_id, seat, confirmed_at)`. Underline the seat pair in both tables. Add a box for `requests` and mark the transaction boundary around the key check, transition and reply insert.

Walk through two distinct keys contending for the same seat. Explain the wait, the second observation and the 409. Now reuse the first key. Its stored reply comes back even if the hold has expired. Next change the key and use a stale token. The token-matching UPDATE changes zero rows. Finally simulate a failure on the reply insert during confirmation. Everything rolls back including the booking and the clearing of the hold. Point to the tests by name. Close with the distinction between a business hold lasting minutes and the database transaction lasting only through the decision.

## Foundation · questions 1–20

1. **Why build this project?** The learning goal is to understand concurrency, persistence and retries through a visible interaction. Add your own motivation only if it is true.
2. **What problem does it solve?** It prevents conflicting promises and duplicate sales when customers act on overlapping availability snapshots.
3. **What is a show?** One scheduled screening of one movie, with a screen, local start time, price and independent inventory.
4. **Can A1 be booked twice?** Once per show. The same label in another show is a different inventory item.
5. **What states can the public see?** AVAILABLE, HELD and CONFIRMED. Selected is a browser highlight.
6. **What is an API?** A contract for calling a service. Here it specifies HTTP methods, paths, bodies, headers and response codes.
7. **Why FastAPI?** It combines typed endpoint declarations, validation, response models and generated OpenAPI documentation in a small amount of code.
8. **What does Uvicorn do?** It runs the ASGI application, listens for HTTP requests and returns the app's responses.
9. **Why synchronous handlers?** Built-in SQLite calls block. Short synchronous routes run in worker threads and keep the control flow straightforward.
10. **What does Pydantic check?** Request types, allowed fields, label syntax, token shape and integer bounds. Existence and ownership require the database.
11. **Why 201 for a hold?** A new temporary reservation has been created. An exact replay returns the stored 201.
12. **Why 409 instead of 422 for a taken seat?** A well-formed request conflicts with current state. A missing required field would fail validation.
13. **What does 503 indicate here?** An SQLite operational error, for example exceeding the lock wait. Retry the same key and investigate persistent failures.
14. **Why SQLite?** It provides local relational constraints, transactions and file persistence without another server to administer.
15. **What is a primary key?** The row's identity. The seat primary key consists of show ID and label together.
16. **What is a foreign key?** A reference that must match a parent row. A booking points to an existing inventory position.
17. **What are database indexes?** Auxiliary lookup structures. The shows index helps filter by movie and order by time, with extra storage and write work.
18. **Why parameterized SQL?** Binding values through placeholders separates user data from the SQL statement and handles quoting.
19. **How does cancellation work?** The service checks the state and clears both token and deadline only for the matching show, seat and token.
20. **What is the difference between a token and a booking ID?** A token authorizes a live hold operation. The booking ID identifies a completed sale.

## Intermediate · questions 21–40

21. **What is a race condition?** Timing between operations affects correctness. Two stale reads followed by unconditional writes could both report success.
22. **How does SeatLock prevent double booking?** It serializes the check and transition inside a writer transaction, verifies the current token and enforces a unique sale per seat and show.
23. **What is a transaction?** A group of database operations committed or undone together. Confirmation includes clearing the token, inserting the sale and saving the reply.
24. **Explain ACID here.** Atomicity groups those writes. Consistency combines valid state transitions and constraints. Isolation hides partial work. Durability preserves committed rows across restarts.
25. **Why BEGIN IMMEDIATE?** It requests writer access before checking the key and seat. A waiting writer makes its decision after the prior writer finishes.
26. **Does SQLite lock only A1?** SQLite has one writer per database. Even independent seats serialize here.
27. **What is WAL?** A write-ahead log holds committed changes until checkpointing. Readers can often continue alongside the writer. It still has a single writer.
28. **Was the benchmark run in WAL mode?** No. This machine used SQLite 3.50.4 and DELETE rollback journaling. The code selects WAL on known fixed versions because of SQLite's documented WAL-reset issue.
29. **What happens when 100 users select one seat?** In the measured local burst with distinct keys, one 201 and 99 conflicts. Timeouts, expired holds or duplicate keys would alter expectations.
30. **Can 100 successful responses refer to a single hold?** Yes. Identical retries with the same key can all receive the same successful body. Count distinct effects separately.
31. **What is idempotency?** Repeating the same logical request has the same effect as performing it once. Here the original response is also durable.
32. **Why include the action in the fingerprint?** Cancel and confirm can have identical JSON bodies but mean different things. They must not share a decision.
33. **How do expired reservations work?** A hold is live only while its deadline is strictly greater than the sampled server time. A fresh hold overwrites expired data.
34. **Why sample time after taking the writer position?** Waiting can consume the whole remaining lease. An earlier sample could authorize a late confirmation.
35. **Does a replay give another two minutes?** No. It returns the recorded deadline, even if that deadline is already past.
36. **How does a stale token fail?** If no live hold exists the state check rejects it. If reassigned, the UPDATE including the old token affects zero rows.
37. **Why is a left join needed?** Unsold inventory lacks a matching booking. A left join preserves those seat rows.
38. **Why store confirmed sales separately?** A permanent booking has its own receipt ID and timestamp. Its presence determines confirmation without a second permanent status flag.
39. **What does the rollback test inject?** A temporary trigger aborts the request-history insert. The test checks the original state, absence of a sale and ability to retry.
40. **What if the server crashes?** A committed decision can be replayed. Uncommitted work is recovered or rolled back. A client with an unknown outcome retries the same key.

## Advanced · questions 41–60

41. **Can two API instances use independent files?** They would have separate inventories and could both sell the same seat. Use a shared transactional authority.
42. **How would PostgreSQL improve this design?** A future version could use row locks for independent seats. A hot seat remains serialized. Retry records still need coordinated uniqueness.
43. **How would you scale to multiple servers?** Put stateless API workers behind a load balancer and share durable inventory, retry records and consistent time decisions through a server database.
44. **How would you add payments?** Record a pending attempt, contact the provider outside the transaction and process verified callbacks idempotently. Recheck the hold and reconcile late success.
45. **Why avoid a lock during payment?** Network delays could block every writer, including unrelated customers. Persist a business state across the wait.
46. **What would production deployment require?** Authentication, scoped keys, TLS, abuse controls, secret protection, retention, backups, monitoring and capacity tests. These are future work.
47. **Why keep idempotency data in the database?** Memory would lose it on restart and could disagree with a committed sale. One database transaction couples them.
48. **What is the cost of storing 409s?** Even a losing contender writes a row. This increases waiting and storage but gives stable retries.
49. **How would you prune request history?** Define a maximum retry window, communicate it, preserve durable business references and test duplicates arriving just beyond that window.
50. **What if two transactions use one key for different bodies?** The first stored result owns the key. The next checks the fingerprint and gets 409 without changing the original record.
51. **Why avoid Python-only locks?** A lock in one process cannot protect another process opening the same database. Database transactions and constraints cover the shared resource.
52. **What if two people use the same token with different confirmation keys?** The first valid transaction books and consumes the hold. The second sees CONFIRMED and returns 409.
53. **Can the confirmation reply arrive after expiry?** Yes. A first decision made before the deadline may commit and travel later. Replays return the earlier recorded decision.
54. **Can polling guarantee fresh availability?** No. A seat can change immediately after a snapshot. POST checks again under the writer lock.
55. **How would you support group booking?** Check all seats in one transaction, reject any conflict, hold them together and confirm all or none. A row-locking system should use a consistent acquisition order.
56. **What does P95 mean in your run?** The nearest-rank value at position `ceil(0.95 × n)` in sorted latencies. At 100 distributed clients it was 2432.07 ms.
57. **Why distinguish direct concurrency tests from the HTTP benchmark?** The former exercise the ledger with controlled time. HTTP also includes networking, parsing, worker scheduling and response handling.
58. **How would you find the source of high P95?** Measure request arrival, transaction acquisition, commit and response separately. Compare repeated runs and report errors alongside timing.
59. **What if you reload during a hold?** This browser implementation loses its in-memory token and pending key. The server keeps the hold until expiry. There is no account recovery flow.
60. **What did AI contribute and what did you do personally?** Identify the assisted implementation, tests, artwork and documentation. Then describe only the experiments, reviews and changes you actually completed and can reproduce.

## Engineering trade-offs

| Decision | Benefit | Cost |
|---|---|---|
| Single SQLite file | Simple local installation and durable transactions | All writes queue together |
| Derived expiry | No scheduler or cleanup races | Expired fields can remain stored |
| Stored full responses | Exact replay across restart | Private data and unbounded history |
| Shared SQL state expression | Readers and writers use one rule | Requires a join and time parameter |
| Four-second polling | Small browser implementation | Extra reads and brief staleness |
| One-seat operation | Easy atomicity and clear ownership | No group purchase |

## Five independent coding exercises

Write a failing test first. Keep your own notes on the prediction, the failure and the final change. Try exercises 1 and 2 during the seven-day plan and reserve the rest for later practice.

1. **Race confirm against cancel.** Start from one live token, release two workers and require one 200 and one 409. Check the final booking count against the winning action. Repeat enough times to exercise the test.
2. **Add a per-show count endpoint.** Return counts of all three states without exposing tokens. The sum must remain 50 before and after expiry. Reuse the same time rule.
3. **Add a fourth film.** Give it three nonoverlapping shows and an appropriate fallback image. Verify existing bookings survive a restart and remove any assumptions about precisely three films in layout and tests.
4. **Persist recovery within a browser tab.** Design how to restore a pending key after refresh, clear sensitive information on completion and handle a reply that arrived after the deadline. Demonstrate with two tabs.
5. **Implement all-or-nothing two-seat holds in a practice copy.** Define the new request, reject duplicate labels, check both positions inside one transaction and prove that an unavailable second seat leaves the first untouched.

**Final rehearsal.** Draw the sequence without notes, run the demo, explain one unexpected outcome and show a test you changed yourself. If you cannot explain a line, trace its inputs and outputs before putting the claim on a résumé.

---

[Study plan](../PROJECT_STATUS.md) · [Project](../README.md)
