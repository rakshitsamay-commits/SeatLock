from dataclasses import dataclass

import pytest

from app.database import Database
from app.main import create_app
from app.services import Ledger
from benchmarks.server import live_client


@dataclass
class Clock:
    now: float = 1000.25

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def database(tmp_path):
    db = Database(tmp_path / "test.db")
    db.initialize()
    return db


@pytest.fixture
def ledger(database, clock):
    return Ledger(database, ttl=10, clock=clock)


@pytest.fixture
def client(tmp_path, clock):
    app = create_app(tmp_path / "api.db", ttl=10, clock=clock, timeout=0.05)
    with live_client(app) as http:
        yield http
