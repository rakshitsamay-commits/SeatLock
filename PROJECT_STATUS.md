# SeatLock v2 · Project status

**Verified locally on 23 December 2026** using Windows, Python 3.13.7 and SQLite 3.50.4. The application, study material and benchmark results are in this separate folder. The original directory had the same file inventory and SHA-256 hashes before and after the work, including its Git metadata. Nothing was published.

## Run the project

Open PowerShell in `SeatLock-v2`. The local `.venv` is already installed here. To start, run the last command below. For a fresh copy, run all three.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Use [SeatLock](http://127.0.0.1:8000/) and [Swagger](http://127.0.0.1:8000/docs). Stop with **Ctrl+C**. Use `$env:SEATLOCK_DB="practice.db"` before startup to use another file or `$env:SEATLOCK_TTL="15"` for a quick expiry demo. Start a fresh terminal to return to defaults. The verification servers have been stopped.

For practice without a running server, use the following commands individually.

```powershell
.\.venv\Scripts\python.exe demo.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest tests/test_concurrency.py -v
.\.venv\Scripts\python.exe -m benchmarks.run
```

## What works

* Three fictional movies, nine fixed showtimes and 450 independent inventory positions in five SQLite tables. Each show has rows A–E with seats 1–10.
* Temporary holds with a 120-second default, server-authoritative expiry, cancellation and persistent confirmation with a unique ID.
* Separate SQLite connections with enforced foreign keys, explicit write transactions, a unique booking constraint and durable response replay. A repeated hold does not change its deadline.
* Seven typed FastAPI endpoints plus OpenAPI and Swagger. Public availability excludes tokens.
* A responsive browser booking flow with film art, show selection, a screen and seat map, timer, four-second refresh, retry handling and receipt.
* A disposable HTTP demo, automated tests, benchmark script, two measured CSVs, 15 learning chapters, 60 interview questions and five coding exercises.

## Verification evidence

| Check | Outcome |
|---|---|
| Original baseline run before v2 | 7 passed, 0 failed. 100 direct contenders produced one hold and 99 conflicts |
| [Ledger tests](tests/test_ledger.py) | 15 passed, 0 failed, including parametrized failure injection and invalid durations |
| [Concurrency tests](tests/test_concurrency.py) | 4 passed, 0 failed, covering 100 contenders, 50 distinct seats, simultaneous retries and expiry under contention |
| [API tests](tests/test_api.py) | 6 passed, 0 failed, using live loopback HTTP with isolated temporary files |
| Complete v2 suite | **25 passed, 0 failed** in the main environment and again on a clean copy. An initial direct Pytest launcher import problem was corrected with [pytest.ini](pytest.ini) |
| Fresh installation | Created another local venv, installed from requirements, passed `pip check`, ran demo and tests, launched the documented Uvicorn command and checked health, default TTL, catalogue, map, homepage, Swagger and schema |
| Browser | Selected a seat, cancelled, held again and confirmed C5. Verified the booking ID, then held C5 for another show. A second tab showed it held and then free after the 40-second test deadline. Inspected desktop and narrow layouts |
| API tools | Swagger rendered all seven operations. OpenAPI response tests covered the documented errors. The README PowerShell example held and released A1 |
| Benchmark | Two complete runs of eight bursts each, zero unexpected failures in both |
| Isolation | Tests, verification, demo and benchmarks use separate files. The regular application database was left unpopulated until first launch |

## End-to-end HTTP results

The [final run](results/verified.csv) covers 370 HTTP requests. Of these, 189 established holds and 181 received expected conflicts. The [earlier run](results/benchmark.csv) had the same outcome counts. Each burst uses its own empty inventory, one shared HTTPX client, one worker per request, distinct retry keys and a real Uvicorn server on loopback.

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

Latency includes conflicts and uses nearest-rank P95. Throughput counts all requests over the burst interval. Each row is one brief burst on one host. The server and load generator shared a process. These figures cannot predict production traffic. See the [measurement guide](learning/13_TESTING_AND_BENCHMARKS.md).

## Boundaries and intentional exclusions

* The installed SQLite 3.50.4 uses DELETE rollback journaling. The selector enables WAL on patched SQLite versions. Version-boundary logic was tested. The performance measurements exercise DELETE only. [Reason for this choice](https://www.sqlite.org/wal.html#the_wal_reset_bug)
* SQLite serializes all writes to one file. Waiting can produce high tail latency and a lock timeout can produce 503. There is no guarantee about which contender wins.
* Server time is authoritative. A GET can lag a competing write. The browser loses in-memory pending keys and tokens on reload. An abandoned hold expires automatically.
* No real customers, authentication, payments, group bookings, refunds, admin workflows, dated screenings, background worker, distributed infrastructure or cloud deployment.
* Keys, tokens and replay data are private demo data stored locally. Request history has no pruning policy. Keep the app on loopback. Protect or exclude local databases when sharing the source.
* Tests simulate SQL failures and reopen a real file. Power outages, actual disk failures, multi-host services and sustained remote load were outside this verification.

## Recommended learning order and seven-day plan

Budget **27 hours**. Use the first half of each block to read and trace, then code or explain without looking. The whole plan fits into seven sessions of 3½–4 hours. Split a session across two days if DSA practice needs more room.

| Day | Hours | Chapters and hands-on task | Evidence to produce yourself |
|---|---:|---|---|
| 1 | 3.5 | [01 Python](learning/01_PYTHON_PREREQUISITES.md), [02 Overview](learning/02_PROJECT_OVERVIEW.md). Launch the UI and demo, practise tuples, objects and a fake clock | Draw the state diagram and predict the four demo replies |
| 2 | 3.5 | [03 HTTP](learning/03_HTTP_AND_REST_APIS.md), [04 FastAPI](learning/04_FASTAPI_FUNDAMENTALS.md). Send requests in Swagger and trace a route | Explain 400, 404, 409, 422 and 503 with examples |
| 3 | 4 | [05 SQL](learning/05_SQL_AND_DATABASES.md), [06 Schema](learning/06_DATABASE_SCHEMA.md). Query a scratch file, join tables and inspect an index | Draw all five tables and explain the two composite constraints |
| 4 | 4 | [07 ACID](learning/07_ACID_PROPERTIES.md), [08 Locking](learning/08_TRANSACTIONS_AND_LOCKING.md), [09 Races](learning/09_RACE_CONDITIONS.md). Run contention and rollback tests | Write the confirm-versus-cancel race from exercise 1 |
| 5 | 4 | [10 Idempotency](learning/10_IDEMPOTENCY.md), [11 Expiry](learning/11_RESERVATION_EXPIRATION.md), [12 Walkthrough](learning/12_COMPLETE_CODE_WALKTHROUGH.md). Recreate the C5 timeline and step through a retry | Explain why a historical 201 can refer to an expired hold |
| 6 | 4 | [13 Testing](learning/13_TESTING_AND_BENCHMARKS.md). Run the HTTP benchmark, calculate a percentile manually and attempt exercise 2 | A new count endpoint with tests in your practice copy and a short interpretation of the CSV |
| 7 | 4 | [14 System design](learning/14_SYSTEM_DESIGN_AND_SCALABILITY.md), [15 Interviews](learning/15_INTERVIEW_PREPARATION.md). Rehearse both pitches and sample questions from each difficulty | Give a live demo, defend one trade-off and explain a change you personally made |

Before using the [résumé suggestions](RESUME_BULLETS.md), explain the transaction in your own words, repeat the benchmark and identify the limits of the evidence. The implementation and learning material were AI-assisted.
