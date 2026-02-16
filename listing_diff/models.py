from __future__ import annotations

from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field


Source = Literal["hotels.com", "vrbo", "airbnb", "unknown"]


class FetchInfo(BaseModel):
    url: str
    status_code: int | None = None
    blocked: bool = False
    error: str | None = None
    fetched_via: Literal["requests", "playwright", "none"] = "none"


class Price(BaseModel):
    currency: str | None = None
    total: float | None = None
    nightly: float | None = None
    raw: dict[str, Any] = Field(default_factory=dict)


class Listing(BaseModel):
    url: str
    source: Source

    name: str | None = None
    property_id: str | None = None

    check_in: date | None = None
    check_out: date | None = None
    guests: int | None = None

    neighborhood: str | None = None
    destination: str | None = None
    address: str | None = None
    lat: float | None = None
    lng: float | None = None

    bedrooms: float | None = None
    beds: float | None = None
    bathrooms: float | None = None
    property_type: str | None = None

    rating: float | None = None
    review_count: int | None = None

    price: Price = Field(default_factory=Price)
    url_params: dict[str, Any] = Field(default_factory=dict)
    amenities: list[str] = Field(default_factory=list)

    fetch: FetchInfo
    notes: list[str] = Field(default_factory=list)


class Report(BaseModel):
    generated_at_utc: str
    urls: list[str]
    listings: list[Listing]

