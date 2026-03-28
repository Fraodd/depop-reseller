"""Parse prices, conditions, and Depop product URLs."""

from __future__ import annotations

import re
from urllib.parse import urlparse

_LISTING_ID_RE = re.compile(r"/products/(\d+)", re.I)


def extract_listing_id_from_url(url: str) -> str | None:
    if not url:
        return None
    m = _LISTING_ID_RE.search(url)
    return m.group(1) if m else None


def parse_price_to_cents(text: str | None, default_currency: str = "USD") -> tuple[int | None, str]:
    """Extract integer cents from strings like '$12.36', '12,36 €', '£10'."""
    if not text:
        return None, default_currency
    t = text.strip()
    currency = default_currency
    if "£" in t or "GBP" in t.upper():
        currency = "GBP"
    elif "€" in t or "EUR" in t.upper():
        currency = "EUR"
    elif "$" in t or "USD" in t.upper():
        currency = "USD"

    digits = re.sub(r"[^\d.,]", "", t)
    if not digits:
        return None, currency
    if digits.count(",") == 1 and digits.count(".") == 0:
        parts = digits.split(",")
        if len(parts[1]) == 2:
            digits = parts[0].replace(",", "") + "." + parts[1]
        else:
            digits = digits.replace(",", ".")
    elif digits.count(".") == 1 and digits.count(",") == 0:
        pass
    else:
        digits = digits.replace(",", "")

    try:
        value = float(digits)
    except ValueError:
        return None, currency
    cents = int(round(value * 100))
    return cents, currency


_CONDITION_MAP = {
    "brand new": "new",
    "new with tags": "new",
    "new w/ tags": "new",
    "nwt": "new",
    "new without tags": "like_new",
    "like new": "like_new",
    "excellent": "like_new",
    "good": "used",
    "used": "used",
    "fair": "used",
    "satisfactory": "used",
}


def normalize_condition(raw: str | None) -> str | None:
    if not raw:
        return None
    key = raw.strip().lower()
    return _CONDITION_MAP.get(key, key if len(key) < 40 else key[:40])
