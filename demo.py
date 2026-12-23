"""Run python demo.py for a self-contained HTTP walkthrough on a throwaway file."""

from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import httpx

from app.main import create_app
from benchmarks.server import live_client


def demonstrate(client: httpx.Client) -> None:
    """Simulate a lost reply, another customer and a successful checkout."""
    seat = {"show_id": 1, "seat": "A1"}
    key = uuid4().hex

    def post(action: str, body: dict, request_id: str) -> httpx.Response:
        response = client.post(
            f"/reservations/{action}", json=body, headers={"Idempotency-Key": request_id}
        )
        data = response.json()
        print(action, response.status_code, data.get("state", data.get("detail")))
        return response

    first = post("hold", seat, key)
    assert first.status_code == 201
    replay = post("hold", seat, key)
    assert replay.status_code == 201 and replay.json() == first.json()
    rival = post("hold", seat, uuid4().hex)
    assert rival.status_code == 409
    body = {**seat, "token": first.json()["token"]}
    confirmed = post("confirm", body, uuid4().hex)
    assert confirmed.status_code == 200
    print("Booking ID", confirmed.json()["booking_id"])
    public = client.get("/shows/1/seats").raise_for_status().json()
    assert public["seats"][0] == {"seat": "A1", "state": "CONFIRMED"}
    print("Public seat", public["seats"][0])


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        app = create_app(Path(folder) / "demo.db", ttl=120)
        with live_client(app) as client:
            demonstrate(client)
