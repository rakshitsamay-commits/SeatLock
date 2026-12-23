# 04 · FastAPI fundamentals

**Goal** — Trace one endpoint and decide whether a problem belongs in input validation or business logic.

An API framework connects incoming HTTP requests to ordinary Python functions. Uvicorn speaks HTTP and calls the FastAPI application through a standard Python server interface called ASGI. In `app.main:app` the part before the colon names the module. The last `app` is the FastAPI object in that file.

## Startup versus request time

Read [main.py](../app/main.py). Importing the module calls `create_app()`. It prepares the settings and router. Uvicorn later enters `lifespan`, runs `db.initialize()` and reaches `yield`. Only then does the app serve requests. This separation lets a test import the factory without creating the normal database.

Most handlers are plain `def` functions. FastAPI runs these in worker threads. Blocking SQLite calls can wait there while the server continues handling other work. The small async pieces in this project are framework hooks for startup and errors. [FastAPI's explanation](https://fastapi.tiangolo.com/async/)

## Read the route

```python
# A shortened version of the route inside make_router
@router.post("/reservations/hold", status_code=201, response_model=Held)
def hold(body: Hold, key: Key, response: Response) -> dict:
    return reply(ledger.change("hold", body, key), response, ledger)
```

The decorator registers a path when Python defines the function. FastAPI examines the annotations. `body` comes from JSON. `Key` uses `Header` to read `Idempotency-Key`. `response` lets the route attach headers. `ledger` comes from the surrounding function. Each app instance has its own settings.

| Incoming value | Where it goes | Outcome |
|---|---|---|
| `{"show_id":"1","seat":"A1"}` | Pydantic | 422, wrong type |
| `{"show_id":1,"seat":"A0"}` | Pydantic | 422, number starts with zero |
| `{"show_id":1,"seat":"F3"}` | Ledger | 404, no such row |
| Correct body but missing header | FastAPI | 422, no key |
| Valid hold for an occupied seat | Ledger | 409, current state conflicts |

The `SeatMap` response model describes public fields. The SQL itself also omits tokens. This makes the boundary easy to review. `reply` raises an HTTP exception for a recorded business error **after** the transaction exits so the error can be replayed.

## Exercise

Compare `GET /shows?movie_id=1` with `GET /shows/1/seats`. Mark which 1 is a query parameter and which is a path parameter. Open `/openapi.json` and search for `Idempotency-Key` and `Held`. Find the fields Swagger expects on input and the fields it promises on output.

**Common mistake.** Writing `async def` around blocking database work does not make it asynchronous. A synchronous route is easy to reason about here.

**Check yourself.** Should a valid seat code always pass? Syntax does not establish existence, availability or ownership. Those require current data.

---

[Study plan](../PROJECT_STATUS.md) · [Project](../README.md) · [Next chapter →](05_SQL_AND_DATABASES.md)
