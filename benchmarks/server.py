"""Run a real Uvicorn server on an unused loopback port for tests and benchmarks."""

import socket
import time
from collections.abc import Iterator
from contextlib import contextmanager
from threading import Thread

import httpx
import uvicorn
from fastapi import FastAPI


@contextmanager
def live_client(app: FastAPI) -> Iterator[httpx.Client]:
    """Own the socket for the full run so another process cannot take our port."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        config = uvicorn.Config(app, log_level="error", access_log=False)
        server = uvicorn.Server(config)
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 15
            while not server.started:
                if not thread.is_alive() or time.monotonic() >= deadline:
                    raise RuntimeError("Uvicorn failed to start.")
                time.sleep(0.01)
            with httpx.Client(
                base_url=f"http://127.0.0.1:{port}", timeout=35, trust_env=False
            ) as client:
                client.get("/health").raise_for_status()
                yield client
        finally:
            server.should_exit = True
            thread.join(timeout=40)
            if thread.is_alive():
                raise RuntimeError("Uvicorn failed to stop.")
