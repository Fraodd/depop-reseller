"""Async multi-keyword scan: Playwright + DB persistence."""

from __future__ import annotations

import asyncio
import logging
import sqlite3
from collections.abc import Callable, Sequence

from playwright.async_api import async_playwright

from depop_reseller.brands.loader import load_brand_map, lookup_brand
from depop_reseller.config.settings import AppSettings
from depop_reseller.models.deal_scoring import compute_deal_score
from depop_reseller.models.fees import estimate_resale_profit_cents
from depop_reseller.models.valuation import estimate_listing_value
from depop_reseller.processing.misspellings import expand_keyword_variants
from depop_reseller.processing.normalize import normalize_condition
from depop_reseller.scraper.browser import launch_browser, new_context
from depop_reseller.scraper.depop_scraper import scrape_keyword
from depop_reseller.scraper.listing import ScrapedListing
from depop_reseller.scraper.rate_limiter import AsyncRateLimiter
from depop_reseller.storage.cache import SessionSeenCache
from depop_reseller.storage.repositories import ListingRepository, ScrapeRunRepository
from depop_reseller.storage import observations_dataframe_rows

logger = logging.getLogger(__name__)


async def run_keyword_on_page(
    page,
    keyword: str,
    settings: AppSettings,
    limiter: AsyncRateLimiter,
    cancel_event: asyncio.Event | None,
) -> list[ScrapedListing]:
    def _cancel() -> bool:
        return bool(cancel_event and cancel_event.is_set())

    return await scrape_keyword(page, keyword, settings, limiter, cancel_check=_cancel)


def persist_batch(
    conn: sqlite3.Connection,
    listings: Sequence[ScrapedListing],
    keyword: str,
    run_id: int,
    session_seen: SessionSeenCache,
) -> int:
    repo = ListingRepository(conn)
    count = 0
    for item in listings:
        price = item.price_cents
        if price is None:
            continue
        if not session_seen.add((item.listing_id, keyword)):
            continue
        repo.upsert_listing(
            listing_id=item.listing_id,
            url=item.url,
            title=item.title,
            brand=item.brand,
            condition=normalize_condition(item.condition),
            currency=item.currency,
            price_cents=price,
            likes=item.likes,
            keyword=keyword,
        )
        if not repo.last_observation_matches(item.listing_id, price, item.likes):
            repo.add_observation(
                item.listing_id,
                price,
                item.likes,
                keyword,
                scrape_run_id=run_id,
            )
        count += 1
    conn.commit()
    return count


async def scan_all_keywords(
    conn: sqlite3.Connection,
    settings: AppSettings,
    keywords: list[str],
    *,
    expand_typos: bool = False,
    cancel_event: asyncio.Event | None = None,
    on_keyword_done: Callable[[str, int, str | None], None] | None = None,
) -> None:
    limiter = AsyncRateLimiter(
        capacity=float(settings.rate_limit.token_bucket_capacity),
        refill_per_sec=settings.rate_limit.token_refill_per_sec,
        min_delay_sec=settings.rate_limit.min_delay_sec,
        max_delay_sec=settings.rate_limit.max_delay_sec,
    )

    session_seen = SessionSeenCache()
    run_repo = ScrapeRunRepository(conn)
    sem = asyncio.Semaphore(max(1, settings.scraper.max_concurrent_keywords))

    async with async_playwright() as p:
        browser = await launch_browser(p, settings.scraper.headless)
        context = await new_context(browser)

        async def one_kw(kw: str) -> None:
            async with sem:
                if cancel_event and cancel_event.is_set():
                    return
                page = await context.new_page()
                page.set_default_timeout(settings.scraper.page_timeout_ms)
                run_id = run_repo.start_run(kw)
                conn.commit()
                err_msg: str | None = None
                rows = 0
                try:
                    variants = [kw]
                    if expand_typos:
                        variants = expand_keyword_variants(kw, include_original=True, max_total=6)
                    total_written = 0
                    for variant in variants:
                        if cancel_event and cancel_event.is_set():
                            break
                        await asyncio.sleep(settings.rate_limit.min_interval_between_searches_sec)
                        batch = await run_keyword_on_page(
                            page, variant, settings, limiter, cancel_event
                        )
                        total_written += persist_batch(conn, batch, kw, run_id, session_seen)
                    rows = total_written
                    run_repo.complete_run(run_id, "ok", rows, None)
                except Exception as e:
                    err_msg = str(e)
                    logger.exception("Keyword failed: %s", kw)
                    run_repo.complete_run(run_id, "error", rows, err_msg)
                finally:
                    await page.close()
                conn.commit()
                if on_keyword_done:
                    on_keyword_done(kw, rows, err_msg)

        await asyncio.gather(*(one_kw(k) for k in keywords))

        await context.close()
        await browser.close()


def build_deal_rows_for_keyword(
    conn: sqlite3.Connection,
    settings: AppSettings,
    keyword: str,
    brand_path,
    limit: int = 500,
) -> list[dict]:
    """Load recent listings + observations pool; return sorted deal dicts for UI."""
    rows = observations_dataframe_rows(conn, keyword, limit=50_000)
    pool_prices = [int(r["price_cents"]) for r in rows if r["price_cents"]]

    brands = load_brand_map(brand_path)
    from depop_reseller.storage.repositories import recent_listings_for_keyword

    listings = recent_listings_for_keyword(conn, keyword, limit=limit)
    out: list[dict] = []

    for r in listings:
        lid = r["listing_id"]
        title = r["title"]
        list_price = r["latest_price_cents"]
        if not list_price:
            continue
        likes = r["latest_likes"]
        brand = lookup_brand(brands, r["brand"])
        cond = r["condition"]

        val = estimate_listing_value(
            pool_prices,
            likes,
            brand,
            cond,
            settings.valuation,
            fallback_price_cents=list_price,
        )
        profit, roi = estimate_resale_profit_cents(list_price, val.estimated_value_cents, settings.fees)
        deal = compute_deal_score(
            list_price,
            val.estimated_value_cents,
            likes,
            title,
            r["updated_at"],
            brand,
            profit,
            roi,
            settings.deal,
        )
        out.append(
            {
                "listing_id": lid,
                "title": title or "",
                "url": r["url"],
                "price_cents": list_price,
                "estimated_cents": val.estimated_value_cents,
                "profit_cents": deal.profit_cents,
                "roi_percent": deal.roi_percent,
                "score": deal.score,
                "confidence": val.confidence,
                "likes": likes or 0,
                "brand": r["brand"] or "",
            }
        )

    out.sort(key=lambda x: x["score"], reverse=True)
    return out
