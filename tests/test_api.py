"""HTTP tests run over loopback against a separate temporary DB per test."""

from contextlib import closing

from app.database import Database

A1 = {"show_id": 1, "seat": "A1"}


def post(client, action, body, key):
    return client.post(
        f"/reservations/{action}", json=body, headers={"Idempotency-Key": key}
    )


def test_catalogue_static_and_swagger(client):
    assert client.get("/health").json() == {"status": "ok", "hold_seconds": 10}
    assert len(client.get("/movies").json()) == 3
    assert len(client.get("/shows").json()) == 9
    shows = client.get("/shows?movie_id=2").json()
    assert len(shows) == 3 and all(show["movie_id"] == 2 for show in shows)
    snapshot = client.get("/shows/1/seats").json()
    assert len(snapshot["seats"]) == 50
    assert snapshot["seats"][9] == {"seat": "A10", "state": "AVAILABLE"}
    assert "SeatLock" in client.get("/").text
    for name in ["style.css", "script.js", "films.png"]:
        assert client.get(f"/static/{name}").is_success
    assert "swagger-ui" in client.get("/docs").text
    paths = client.get("/openapi.json").json()["paths"]
    assert len(paths) == 7 and "post" in paths["/reservations/confirm"]
    responses = paths["/reservations/hold"]["post"]["responses"]
    assert set(responses) == {"201", "400", "404", "409", "422", "503"}
    assert responses["422"]["content"]["application/json"]["schema"]["$ref"].endswith("/Error")


def test_http_hold_replay_rival_confirm_and_privacy(client, clock):
    held = post(client, "hold", A1, "one")
    assert held.status_code == 201
    assert held.headers["cache-control"] == "no-store"
    data = held.json()
    assert data["expires_at"] == clock.now + 10
    clock.now += 5
    replay = post(client, "hold", A1, "one")
    assert replay.json() == data and float(replay.headers["x-server-time"]) == clock.now
    public = client.get("/shows/1/seats")
    assert public.json()["seats"][0] == {"seat": "A1", "state": "HELD"}
    assert data["token"] not in public.text and "token" not in public.text
    assert post(client, "hold", A1, "two").status_code == 409
    assert post(client, "confirm", {**A1, "token": "wrong"}, "fake").status_code == 409
    body = {**A1, "token": data["token"]}
    confirmed = post(client, "confirm", body, "finish")
    assert confirmed.status_code == 200 and confirmed.json()["booking_id"]
    assert post(client, "confirm", body, "finish").json() == confirmed.json()
    assert post(client, "confirm", body, "again").status_code == 409
    assert client.get("/shows/1/seats").json()["seats"][0]["state"] == "CONFIRMED"


def test_http_expiry_and_cancel(client, clock):
    data = post(client, "hold", A1, "first").json()
    clock.now += 10
    assert post(client, "confirm", {**A1, "token": data["token"]}, "late").status_code == 409
    second = post(client, "hold", A1, "next").json()
    released = post(client, "cancel", {**A1, "token": second["token"]}, "release")
    assert released.status_code == 200 and released.json()["state"] == "AVAILABLE"


def test_missing_show_or_seat(client):
    assert client.get("/shows/999/seats").status_code == 404
    assert post(client, "hold", {**A1, "show_id": 999}, "unknown").status_code == 404
    assert post(client, "hold", {**A1, "seat": "Z9"}, "missing").status_code == 404
    assert post(client, "hold", A1, "missing").status_code == 409


def test_api_validation(client):
    url = "/reservations/hold"
    assert client.get("/shows/0/seats").status_code == 422
    assert client.get("/shows/9223372036854775808/seats").status_code == 422
    assert client.post(url, json=A1).status_code == 422
    invalid = client.post(url, content="{", headers={"Content-Type": "application/json"})
    assert invalid.status_code == 400
    assert post(client, "hold", A1, "has space").status_code == 422
    for body in [{}, {**A1, "show_id": True}, {**A1, "show_id": 2**64},
                 {**A1, "seat": "A 1"}, {**A1, "token": "not-allowed"}]:
        assert post(client, "hold", body, "k").status_code == 422
    assert post(client, "confirm", A1, "k").status_code == 422
    assert post(client, "hold", A1, "k").status_code == 201


def test_lock_timeout_can_be_retried(client, tmp_path):
    with closing(Database(tmp_path / "api.db").connect()) as writer:
        writer.execute("BEGIN IMMEDIATE")
        blocked = post(client, "hold", A1, "wait")
        assert blocked.status_code == 503 and blocked.headers["retry-after"] == "1"
        writer.rollback()
    assert post(client, "hold", A1, "wait").status_code == 201
