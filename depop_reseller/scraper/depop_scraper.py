"""Depop search scrape: URL build, pagination via scroll, extraction."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from urllib.parse import urlencode

from playwright.async_api import Page, TimeoutError as PlaywrightTimeout

from depop_reseller.config.settings import AppSettings
from depop_reseller.processing.normalize import parse_price_to_cents
from depop_reseller.scraper.listing import ScrapedListing
from depop_reseller.scraper.rate_limiter import AsyncRateLimiter
from depop_reseller.scraper.retry import NonRetryableError, async_retry
from depop_reseller.scraper import selectors

logger = logging.getLogger(__name__)

DEPOP_SEARCH_BASE = "https://www.depop.com/search/"

_LIKES_RE = re.compile(r"(\d+)\s+likes?\b", re.I)
_SIZE_LINE = re.compile(
    r"^(XXS|XS|S|M|L|XL|XXL|XXXL|Other|\d+)\s*$",
    re.I,
)


def infer_listing_title(link_title: str | None, blob: str | None) -> str | None:
    """
    Depop often omits aria-label on product anchors; use the first substantive
    line from the card text (skip prices, sizes, likes-only lines).
    """
    if link_title and str(link_title).strip():
        return str(link_title).strip()[:500]
    if not blob:
        return None
    for line in blob.splitlines():
        t = line.strip()
        if len(t) < 3:
            continue
        if parse_price_to_cents(t)[0] is not None:
            continue
        if _LIKES_RE.fullmatch(t) or (_LIKES_RE.search(t) and len(t) < 24):
            continue
        if _SIZE_LINE.match(t):
            continue
        return t[:500]
    return None


def build_search_url(keyword: str, sort: str | None = None) -> str:
    params: dict[str, str] = {"q": keyword.strip()}
    if sort:
        params["sort"] = sort
    return f"{DEPOP_SEARCH_BASE}?{urlencode(params)}"


def _parse_blob(blob: str, title: str | None) -> tuple[int | None, str, int | None, str | None]:
    currency = "USD"
    price_cents: int | None = None
    likes: int | None = None
    text = blob or ""
    lm = _LIKES_RE.search(text)
    if lm:
        try:
            likes = int(lm.group(1))
        except ValueError:
            likes = None
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        cents, cur = parse_price_to_cents(line)
        if cents is not None:
            price_cents = cents
            currency = cur
            break
    if price_cents is None:
        cents, cur = parse_price_to_cents(text[:200])
        if cents is not None:
            price_cents = cents
            currency = cur
    brand = None
    if title:
        parts = title.split()
        if parts:
            brand = parts[0] if len(parts[0]) > 2 else None
    return price_cents, currency, likes, brand


async def _scroll_page(page: Page, human_like: bool) -> None:
    await page.mouse.wheel(0, 1800)
    if human_like:
        await page.wait_for_timeout(400)
        await page.mouse.move(200, 300)


async def scrape_keyword(
    page: Page,
    keyword: str,
    settings: AppSettings,
    limiter: AsyncRateLimiter,
    cancel_check: Callable[[], bool] | None = None,
) -> list[ScrapedListing]:
    url = build_search_url(keyword)
    logger.info("Navigating search: %s", url)

    async def _nav() -> None:
        await limiter.acquire(2.0)
        await page.goto(url, wait_until="domcontentloaded", timeout=settings.scraper.navigation_timeout_ms)

    await async_retry(
        _nav,
        max_attempts=settings.scraper.retry_max_attempts,
        base_delay_sec=settings.scraper.retry_base_delay_sec,
    )

    try:
        await page.wait_for_selector(selectors.PRODUCT_LINK, timeout=settings.scraper.page_timeout_ms)
    except PlaywrightTimeout as e:
        logger.error("No product links for keyword=%s: %s", keyword, e)
        raise NonRetryableError(f"No listings found for {keyword!r}") from e

    seen_ids: set[str] = set()
    results: list[ScrapedListing] = []
    max_pages = settings.scraper.max_pages_per_keyword
    stagnant_rounds = 0

    for _ in range(max_pages):
        if cancel_check and cancel_check():
            break
        await limiter.acquire(1.0)
        raw = await page.evaluate(selectors.EXTRACT_LISTINGS_JS)
        if not isinstance(raw, list):
            raw = []
        before = len(seen_ids)
        for row in raw:
            if not isinstance(row, dict):
                continue
            lid = str(row.get("id", ""))
            if not lid or lid in seen_ids:
                continue
            seen_ids.add(lid)
            href = str(row.get("url", ""))
            tit = row.get("title")
            blob = str(row.get("blob", ""))
            resolved_title = infer_listing_title(tit if isinstance(tit, str) else None, blob)
            price_cents, currency, likes, brand = _parse_blob(blob, resolved_title)
            results.append(
                ScrapedListing(
                    listing_id=lid,
                    url=href or f"https://www.depop.com/products/{lid}/",
                    title=resolved_title,
                    price_cents=price_cents,
                    currency=currency,
                    brand=brand,
                    likes=likes,
                    condition=None,
                    listed_at=None,
                    keyword=keyword,
                )
            )
        added = len(seen_ids) - before
        if added == 0:
            stagnant_rounds += 1
            if stagnant_rounds >= 3:
                break
        else:
            stagnant_rounds = 0
        await _scroll_page(page, settings.scraper.human_like_scroll)
        await page.wait_for_timeout(800)

    await limiter.acquire(0.5)
    logger.info("Keyword %r: extracted %s listings", keyword, len(results))
    return results
