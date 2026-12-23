# 01 · Python prerequisites

**Goal** — Read a single reservation from function call to return value. A few language features do most of the work. Follow along in the Python prompt after the [installation](../README.md). Run `.\.venv\Scripts\python.exe` from the project folder. Use `exit()` to return to PowerShell.

## From a drawing to a data structure

On a seating drawing, A1 is meaningful only with a show number. Python can represent that pair several ways.

```python
position = (1, "A1")                    # tuple, order matters
body = {"show_id": 1, "seat": "A1"}      # dictionary, look up by name
rows = [body, {"show_id": 2, "seat": "A1"}]
print(rows[1]["show_id"])               # 2, list indexes start at 0
reply = {**body, "state": "HELD"}        # copy fields into a new dictionary
print(body)                             # still has two fields
```

`1` is an integer. `"1"` is text. `1000.25` is a floating-point number. `None` means absent. `True` and `False` are booleans. The strict request model rejects `True` as a show ID even though Python treats booleans as a special kind of integer.

## Functions package decisions

```python
def live(deadline: float | None, now: float) -> bool:
    return deadline is not None and deadline > now

print(live(1010.25, 1010.25))  # False
```

Indentation defines the function body. The annotations describe expected values to readers and tools. Ordinary Python does not enforce them. Pydantic checks the incoming request separately. With `and`, Python skips the second condition when the first is false. That avoids comparing `None` to a number.

```python
from app.models import Hold, WithToken

request = Hold(show_id=1, seat="A1")
print(request.seat, request.model_dump())
checkout = WithToken(**request.model_dump(), token="example")
code, data = (201, {"state": "HELD"})
print(code, data["state"])
```

`Hold` is a class, a definition for many request objects. `request` is one instance. `WithToken` extends those two fields with a required token. `**` here passes dictionary entries as named arguments. The last assignment unpacks a pair, just like `Ledger.change` returns.

## State, resources and time

A `Ledger` instance remembers settings through `self`. Calls such as `ledger.seats(1)` automatically pass the instance as the first argument. It remembers the clock function, not the current time.

```python
now = 1000.25
def clock():
    return now

read_time = clock
saved_time = clock()
now += 10
print(read_time(), saved_time)  # 1010.25, 1000.25
```

A database connection is a resource much like a file. `with closing(db)` ensures it closes even after an exception. `with db` has a different job. It commits a successful open transaction or rolls it back after an exception. In our code `BEGIN IMMEDIATE` opens the transaction explicitly. Read the nested lifetimes in [services.py](../app/services.py).

## Try it

1. Use a list comprehension to collect seat names from `rows` where `show_id == 2`.
2. Construct `Hold(show_id="1", seat="A1")`. Read the exception and fix the input.
3. Predict what changes if `>` becomes `>=` in `live`. Compare it with the SQL in `SEAT_QUERY`.

**Check yourself.** Why pass `clock` instead of `clock()`? A callable lets each operation observe a different instant. Saving a number once would freeze all future checks.

---

[Study plan](../PROJECT_STATUS.md) · [Project](../README.md) · [Next chapter →](02_PROJECT_OVERVIEW.md)
