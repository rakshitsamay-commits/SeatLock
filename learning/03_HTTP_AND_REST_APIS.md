# 03 · HTTP and REST APIs

**Goal** — Send requests from outside the website and interpret every outcome.

HTTP is a request and response protocol. A URL identifies a server and a path. In `http://127.0.0.1:8000/movies`, `127.0.0.1` points at this machine, `8000` is the listening port and `/movies` is the path. A method says what to do. GET retrieves data. POST submits an operation. REST encourages resource-oriented paths and standard HTTP semantics. The three POST paths here name explicit business actions.

## Read one request as a form

```http
POST /reservations/hold HTTP/1.1
Host: 127.0.0.1:8000
Content-Type: application/json
Idempotency-Key: classroom-001

{"show_id":1,"seat":"A1"}
```

The first line names the operation. Headers describe the request. A blank line separates the JSON body. A real HTTP client adds transport details such as the body length. JSON requires double quotes. This example uses a short teaching key. Use a fresh random UUID in the actual client. Anyone with the same key and body can replay that response in this local demo.

An illustrative success body, with a shortened token and artificial time, is shown below.

```json
{"show_id":1,"seat":"A1","state":"HELD","token":"example","expires_at":1120.25}
```

The response status is 201. Send the real returned token with the same seat and show to confirm or cancel. Use a **different key** for that new action. A token proves control of this particular hold. The booking ID is a receipt.

| Code | Example | Client response |
|---|---|---|
| 200 | Read, confirm or cancel | Display the result |
| 201 | Hold created or replayed | Check its absolute deadline |
| 400 | Broken JSON | Fix the syntax |
| 404 | Well-formed `Z9` outside the inventory | Check show and seat |
| 409 | Seat taken, wrong token or changed request under one key | Read detail and refresh |
| 422 | Missing key, absent token or malformed seat | Correct the input |
| 503 | Writer lock timeout | Retry the same operation with the same key |

## Hands-on with Swagger

1. Start the server and open [Swagger](http://127.0.0.1:8000/docs). Expand GET `/shows` and choose **Try it out**. Filter by `movie_id` 1 and execute.
2. Choose a show ID. Read its map. Pick a free seat. Use POST `/reservations/hold` with a fresh key. Copy the returned token privately.
3. Execute the exact hold again. Compare both deadlines. Change only the seat and execute with the same key. Expect 409.
4. Use POST `/reservations/cancel` with the original position, token and a new key. Read the map again.

**Common mistake.** A missing HTTP reply leaves the outcome unknown. The server may have committed. Reusing the key lets you recover its recorded answer.

**Check yourself.** Why can GET availability be safe to refresh frequently? The query computes expiry without writing a record. A GET cannot reserve a seat.

---

[Study plan](../PROJECT_STATUS.md) · [Project](../README.md) · [Next chapter →](04_FASTAPI_FUNDAMENTALS.md)
