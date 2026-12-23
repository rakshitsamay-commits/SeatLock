# 13 · Testing and benchmarks

**Goal** — Separate a correctness assertion from a timing measurement. A fast double booking is still wrong.

## Run from the project root

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest tests/test_concurrency.py -v
.\.venv\Scripts\python.exe -m pytest -v -k "expiry or rollback or failed_reply"
.\.venv\Scripts\python.exe -m benchmarks.run
```

Pytest finds functions beginning with `test_`. An assertion is a prediction that must hold. A fixture supplies repeatable setup. Parametrization runs the same reasoning against multiple inputs. Run one failing test by copying its path and function name from the output, for example `python -m pytest tests/test_ledger.py::test_cancel_and_rebook -v` with the environment active.

| Layer | Entry point | What it proves |
|---|---|---|
| Ledger | [test_ledger.py](../tests/test_ledger.py) | Transitions, error cases, constraints, replay, rollback, reopening |
| Contention | [test_concurrency.py](../tests/test_concurrency.py) | Concurrent worker results over independent real SQLite connections |
| HTTP contract | [test_api.py](../tests/test_api.py) | Request parsing, codes, headers, JSON, static assets, OpenAPI, timeout and retry over loopback |
| HTTP load | [run.py](../benchmarks/run.py) | Outcomes and elapsed times for eight bursts of hold requests |

[conftest.py](../tests/conftest.py) supplies `Clock`, `clock`, `database`, `ledger` and `client`. `tmp_path` is different per test. HTTP tests start a Uvicorn server with a 50 ms SQLite lock timeout so one test can provoke 503 quickly. The demo and benchmarks use temporary directories and the normal 20-second timeout. They never require the regular app to be running.

## Read one concurrency test

`race` creates N worker threads and a barrier. Each worker waits until everyone is ready. They call the ledger directly. `test_one_winner_out_of_100` checks both the status counts and the usability of the winner's token. The clock is fixed so a slow thread cannot accidentally introduce a second lease interval.

`test_waiters_see_expiration_after_lock` uses a separate blocking writer and a trace callback in the two contender connections. Both reach the start of `BEGIN IMMEDIATE`. The test advances the clock before allowing them to proceed. Either ordering must give the same result. The test provides a reproducible boundary without guessing how long the scheduler takes.

## From a measurement to a CSV

1. `main` starts a separate app and file per workload and size. `live_client` starts a local server on an unused port. Client and server run in the same process on different threads.
2. Health and catalogue reads occur before timing. `targets` creates one shared destination or unique pairs by cycling through shows for each seat. All shows start with identical empty inventory.
3. `burst` uses one HTTPX client shared by N threads. Each worker in `send` issues exactly one HTTP POST with its own key after the barrier. Threads may reach the server at different times. Server worker and client connection limits can introduce queuing.
4. `perf_counter` measures from just before the POST to receipt of the response or transport failure. Mean, median and P95 include conflicts. Throughput uses first request start to last completion. Server startup, preparation and teardown are excluded.
5. Each burst appends a row to a fresh timestamped CSV. Unexpected statuses and transport errors count as failures. A 409 in the distributed workload is both a conflict and unexpected. The script also exits unsuccessfully if the winner count differs from the expected number.

### Calculate by hand

For illustrative latencies of 10, 12, 13, 20 and 95 ms, the mean is 30 ms and the median is 13 ms. Nearest-rank P95 picks observation `ceil(0.95 × 5) = 5`, or 95 ms. With ten observations P95 is also the maximum. If five requests finish in an overlapping interval of 0.10 seconds, throughput is 50 requests/s. Adding the latencies would count shared waiting time more than once.

### Interpret the real run

[Final CSV](../results/verified.csv) shows one winner and 99 conflicts at 100 competing clients. The 100 distinct targets all succeeded. The latter P95 was 2432.07 ms. In the [earlier run](../results/benchmark.csv) it was 3452.67 ms. These are two observations on one Windows machine. Their difference cannot establish an optimization. A conflict also writes an idempotency record, so it still competes for write access.

**Limitations.** One burst per row, hold-only traffic, shared host and process, loopback, small database and no real payment latency. Results include scheduling, HTTP parsing and SQLite waiting. No isolated database timings, sustained traffic, remote clients or production capacity were measured.

**Exercise.** Repeat three times, keep each CSV and compare the spread of P95 at 25 and 100 clients. If outcomes differ, first check for 503s and timeouts before claiming a performance change. Explain why a good median can coexist with a slow P95.

---

[Study plan](../PROJECT_STATUS.md) · [Project](../README.md) · [Next chapter →](14_SYSTEM_DESIGN_AND_SCALABILITY.md)
