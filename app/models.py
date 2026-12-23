"""Only validated JSON bodies reach the transaction layer."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Hold(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    show_id: int = Field(gt=0, le=2**63 - 1)
    seat: str = Field(pattern=r"^[A-Z][1-9][0-9]?$", examples=["A1"])


class WithToken(Hold):
    token: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")


class Movie(BaseModel):
    id: int
    title: str
    genre: str
    minutes: int


class Show(BaseModel):
    id: int
    movie_id: int
    screen: int
    starts_at: str
    price_inr: int


class Seat(BaseModel):
    seat: str
    state: Literal["AVAILABLE", "HELD", "CONFIRMED"]


class SeatMap(BaseModel):
    show_id: int
    server_time: float
    seats: list[Seat]


class Held(Hold):
    state: Literal["HELD"]
    token: str
    expires_at: float


class Booking(Hold):
    state: Literal["CONFIRMED"]
    booking_id: str


class Released(Hold):
    state: Literal["AVAILABLE"]


class Error(BaseModel):
    detail: str
