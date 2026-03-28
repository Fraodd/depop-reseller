"""Playwright browser context factory with UA rotation."""

from __future__ import annotations

import random
from typing import Any

from playwright.async_api import Browser, Playwright, async_playwright

_USER_AGENTS = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36 Edg/121.0.0.0",
)


async def launch_browser(p: Playwright, headless: bool) -> Browser:
    return await p.chromium.launch(
        headless=headless,
        args=["--disable-blink-features=AutomationControlled"],
    )


def pick_user_agent() -> str:
    return random.choice(_USER_AGENTS)


async def new_context(browser: Browser, **extra: Any) -> Any:
    return await browser.new_context(
        user_agent=pick_user_agent(),
        viewport={"width": 1365, "height": 900},
        locale="en-US",
        timezone_id="America/New_York",
        **extra,
    )


async def playwright_session(headless: bool):
    """Async context manager yielding (playwright, browser, context, page)."""
    p = await async_playwright().start()
    browser = await launch_browser(p, headless)
    context = await new_context(browser)
    page = await context.new_page()
    return p, browser, context, page
