"""Run eight independent HTTP bursts with python -m benchmarks.run."""

import csv
import math
import platform
import sqlite3
import statistics
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from time import perf_counter

import httpx

from app.database import journal_mode
from app.main import create_app
from benchmarks.server import live_client


def targets(client: httpx.Client, count: int, workload: str) -> list[dict]:
    """Read fresh inventory outside the measurement. Alternate shows for each seat."""
    shows = client.get("/shows").raise_for_status().json()
    seats = client.get("/shows/1/seats").raise_for_status().json()["seats"]
    choices = [
        {"show_id": show["id"], "seat": row["seat"]}
        for row in seats for show in shows
    ]
    return [choices[0]] * count if workload == "same" else choices[:count]


def burst(client: httpx.Client, count: int, workload: str) -> dict:
    bodies = targets(client, count, workload)
    gate = Barrier(count, timeout=30)

    def send(i: int) -> tuple[int, float, float]:
        headers = {"Idempotency-Key": f"client-{i}"}
        gate.wait()
        start = perf_counter()
        try:
            response = client.post("/reservations/hold", headers=headers, json=bodies[i])
            status = response.status_code
        except httpx.HTTPError as error:
            print(f"Client {i}: {error}")
            status = 0
        return status, start, perf_counter()

    with ThreadPoolExecutor(max_workers=count) as pool:
        samples = list(pool.map(send, range(count)))
    codes = [code for code, _, _ in samples]
    times = sorted((end - start) * 1000 for _, start, end in samples)
    elapsed = max(end for _, _, end in samples) - min(start for _, start, _ in samples)
    success = codes.count(201)
    conflicts = codes.count(409)
    # Conflicts are expected only in the single-seat workload.
    unexpected = count - success - (conflicts if workload == "same" else 0)
    return {
        "workload": workload, "clients": count, "requests": len(samples),
        "success": success, "conflicts": conflicts, "unexpected": unexpected,
        "avg_ms": round(statistics.mean(times), 2),
        "median_ms": round(statistics.median(times), 2),
        "p95_ms": round(times[math.ceil(0.95 * count) - 1], 2),
        "requests_per_sec": round(count / elapsed, 2),
        "python": platform.python_version(), "os": platform.system(),
        "sqlite": sqlite3.sqlite_version, "journal": journal_mode(sqlite3.sqlite_version_info),
    }


def main() -> None:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    folder = Path("results")
    folder.mkdir(exist_ok=True)
    path = folder / f"run-{stamp}.csv"
    passed = True
    with TemporaryDirectory() as temp, path.open("x", newline="", encoding="utf-8") as file:
        writer = None
        for workload in ("same", "distributed"):
            for count in (10, 25, 50, 100):
                db = Path(temp) / f"{workload}-{count}.db"
                with live_client(create_app(db, ttl=120)) as client:
                    row = burst(client, count, workload)
                if writer is None:
                    writer = csv.DictWriter(file, fieldnames=row.keys())
                    writer.writeheader()
                writer.writerow(row)
                file.flush()
                print(row, flush=True)
                expected = 1 if workload == "same" else count
                if row["success"] != expected or row["unexpected"]:
                    passed = False
    print(f"Saved {path}")
    if not passed:
        raise SystemExit("Unexpected results. Check outcomes before reporting performance.")


if __name__ == "__main__":
    main()
