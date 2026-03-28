"""Deal score 0–100, combining underprice, demand, freshness, brand."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone

from depop_reseller.brands.loader import BrandInfo
from depop_reseller.config.settings import DealConfig


@dataclass
class DealResult:
    score: float
    profit_cents: int
    roi_percent: float


_TIER_BRAND_SCORE = {
    "hype": 95.0,
    "high": 80.0,
    "mid": 60.0,
    "unknown": 40.0,
}


def _underprice_component(list_price_cents: int, estimated_cents: float) -> float:
    if estimated_cents <= 0 or list_price_cents <= 0:
        return 0.0
    ratio = (estimated_cents - list_price_cents) / estimated_cents
    ratio = max(0.0, min(1.0, ratio))
    return ratio * 100.0


def _demand_component(likes: int | None, title: str | None, cfg: DealConfig) -> float:
    like_score = 0.0
    if likes and likes > 0:
        like_score = min(100.0, math.log1p(likes) / math.log1p(500) * 100.0)
    title_score = 0.0
    if title:
        low = title.lower()
        hits = sum(1 for k in cfg.hype_keywords if k in low)
        title_score = min(100.0, hits * 25.0)
    return min(100.0, 0.6 * like_score + 0.4 * title_score)


def _freshness_component(updated_at_iso: str | None) -> float:
    if not updated_at_iso:
        return 50.0
    try:
        ts = datetime.fromisoformat(updated_at_iso.replace("Z", "+00:00"))
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        age_hours = (datetime.now(timezone.utc) - ts).total_seconds() / 3600.0
    except ValueError:
        return 50.0
    if age_hours < 6:
        return 100.0
    if age_hours < 24:
        return 85.0
    if age_hours < 72:
        return 65.0
    if age_hours < 168:
        return 45.0
    return 25.0


def _brand_component(brand: BrandInfo) -> float:
    return _TIER_BRAND_SCORE.get(brand.tier.lower(), 40.0)


def compute_deal_score(
    list_price_cents: int,
    estimated_value_cents: float,
    likes: int | None,
    title: str | None,
    updated_at_iso: str | None,
    brand: BrandInfo,
    profit_cents: int,
    roi_percent: float,
    cfg: DealConfig,
) -> DealResult:
    w = cfg.score_weights
    total_w = sum(w.values()) or 1.0
    u = _underprice_component(list_price_cents, estimated_value_cents)
    d = _demand_component(likes, title, cfg)
    f = _freshness_component(updated_at_iso)
    b = _brand_component(brand)
    score = (
        w.get("underprice", 0) * u
        + w.get("demand", 0) * d
        + w.get("freshness", 0) * f
        + w.get("brand", 0) * b
    ) / total_w
    score = max(0.0, min(100.0, score))
    return DealResult(score=score, profit_cents=profit_cents, roi_percent=roi_percent)
