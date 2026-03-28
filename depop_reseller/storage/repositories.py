"""Data access for listings, observations, and scrape runs."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Sequence


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass
class ListingRow:
    listing_id: str
    url: str
    title: str | None
    brand: str | None
    condition: str | None
    currency: str
    latest_price_cents: int | None
    latest_likes: int | None
    keyword_last_seen: str | None
    updated_at: str


class ListingRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def upsert_listing(
        self,
        listing_id: str,
        url: str,
        title: str | None,
        brand: str | None,
        condition: str | None,
        currency: str,
        price_cents: int | None,
        likes: int | None,
        keyword: str,
        now: str | None = None,
    ) -> None:
        ts = now or _utc_now_iso()
        self._conn.execute(
            """
            INSERT INTO listings (
                listing_id, url, title, brand, condition, currency,
                latest_price_cents, latest_likes, keyword_last_seen, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(listing_id) DO UPDATE SET
                url = excluded.url,
                title = COALESCE(excluded.title, listings.title),
                brand = COALESCE(excluded.brand, listings.brand),
                condition = COALESCE(excluded.condition, listings.condition),
                currency = excluded.currency,
                latest_price_cents = COALESCE(excluded.latest_price_cents, listings.latest_price_cents),
                latest_likes = COALESCE(excluded.latest_likes, listings.latest_likes),
                keyword_last_seen = excluded.keyword_last_seen,
                updated_at = excluded.updated_at
            """,
            (
                listing_id,
                url,
                title,
                brand,
                condition,
                currency,
                price_cents,
                likes,
                keyword,
                ts,
            ),
        )

    def add_observation(
        self,
        listing_id: str,
        price_cents: int,
        likes: int | None,
        keyword: str,
        scrape_run_id: int | None = None,
        now: str | None = None,
    ) -> None:
        ts = now or _utc_now_iso()
        self._conn.execute(
            """
            INSERT INTO price_observations
            (listing_id, observed_at, price_cents, likes, keyword, scrape_run_id)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (listing_id, ts, price_cents, likes, keyword, scrape_run_id),
        )

    def last_observation_matches(
        self,
        listing_id: str,
        price_cents: int,
        likes: int | None,
        window_seconds: int = 3600,
    ) -> bool:
        row = self._conn.execute(
            """
            SELECT price_cents, likes, observed_at FROM price_observations
            WHERE listing_id = ?
            ORDER BY id DESC LIMIT 1
            """,
            (listing_id,),
        ).fetchone()
        if not row:
            return False
        p, lk, obs_at = row[0], row[1], row[2]
        if p != price_cents or lk != likes:
            return False
        try:
            prev = datetime.fromisoformat(obs_at.replace("Z", "+00:00"))
            if prev.tzinfo is None:
                prev = prev.replace(tzinfo=timezone.utc)
            now = datetime.now(timezone.utc)
            delta = (now - prev).total_seconds()
            return delta < window_seconds
        except ValueError:
            return False


class ScrapeRunRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def start_run(self, keyword: str) -> int:
        cur = self._conn.execute(
            """
            INSERT INTO scrape_runs (started_at, keyword, status, rows_ingested)
            VALUES (?, ?, 'running', 0)
            """,
            (_utc_now_iso(), keyword),
        )
        return int(cur.lastrowid)

    def complete_run(
        self,
        run_id: int,
        status: str,
        rows: int,
        error: str | None = None,
    ) -> None:
        self._conn.execute(
            """
            UPDATE scrape_runs
            SET ended_at = ?, status = ?, rows_ingested = ?, error_message = ?
            WHERE id = ?
            """,
            (_utc_now_iso(), status, rows, error, run_id),
        )


def observations_dataframe_rows(
    conn: sqlite3.Connection,
    keyword: str | None,
    limit: int = 20_000,
) -> list[sqlite3.Row]:
    if keyword:
        cur = conn.execute(
            """
            SELECT listing_id, observed_at, price_cents, likes, keyword
            FROM price_observations
            WHERE keyword = ?
            ORDER BY observed_at DESC
            LIMIT ?
            """,
            (keyword, limit),
        )
    else:
        cur = conn.execute(
            """
            SELECT listing_id, observed_at, price_cents, likes, keyword
            FROM price_observations
            ORDER BY observed_at DESC
            LIMIT ?
            """,
            (limit,),
        )
    return cur.fetchall()


def recent_listings_for_keyword(
    conn: sqlite3.Connection,
    keyword: str,
    limit: int = 5000,
) -> Sequence[sqlite3.Row]:
    cur = conn.execute(
        """
        SELECT l.listing_id, l.url, l.title, l.brand, l.condition, l.currency,
               l.latest_price_cents, l.latest_likes, l.keyword_last_seen, l.updated_at
        FROM listings l
        WHERE l.keyword_last_seen = ?
        ORDER BY l.updated_at DESC
        LIMIT ?
        """,
        (keyword, limit),
    )
    return cur.fetchall()
