# SeatLock résumé suggestions

Choose two or three points you can demonstrate. These describe the AI-assisted project. Use first-person action verbs only for work you personally performed and verified.

* FastAPI and SQLite movie reservation system with 450 show-specific seat positions, expiring holds and persistent booking IDs.
* Transactional booking flow using `BEGIN IMMEDIATE`, token checks and a unique show-seat constraint, with durable idempotency records for safe retries.
* 25 passing Pytest cases covering concurrent holds, stale tokens, restart persistence, HTTP validation and rollback after an injected database failure.
* Local HTTP benchmark with 100 concurrent clients yielded one hold and 99 conflicts for a single seat, and 100 successful holds across distinct positions.

[Measured results](results/verified.csv) · [Test cases](tests/test_concurrency.py) · [Methodology](learning/13_TESTING_AND_BENCHMARKS.md)

The 100 clients were simulated on one computer. Report them as a local test. There are no verified production traffic, business impact or speedup figures.
