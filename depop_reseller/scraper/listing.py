"""Scraped listing record (normalized before DB insert)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class ScrapedListing:
    listing_id: str
    url: str
    title: str | None = None
    price_cents: int | None = None
    currency: str = "USD"
    brand: str | None = None
    likes: int | None = None
    condition: str | None = None
    listed_at: str | None = None
    keyword: str = ""
    scraped_at: str = field(default_factory=lambda: datetime.now(timezone.utc).replace(microsecond=0).isoformat())
