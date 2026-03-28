"""Median / IQR valuation with likes, brand, and condition adjustments."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

import numpy as np
import pandas as pd

from depop_reseller.brands.loader import BrandInfo
from depop_reseller.config.settings import ValuationConfig

_CONDITION_MULT = {
    "new": 1.12,
    "like_new": 1.06,
    "used": 1.0,
    "unknown": 1.0,
}


@dataclass
class ValuationResult:
    estimated_value_cents: float
    confidence: float
    baseline_median_cents: float
    sample_size: int


def _condition_multiplier(condition: str | None) -> float:
    if not condition:
        return _CONDITION_MULT["unknown"]
    return _CONDITION_MULT.get(condition.lower(), 1.0)


def robust_median_cents(prices: Sequence[int], cfg: ValuationConfig) -> tuple[float, int]:
    arr = np.array([p for p in prices if p and p > 0], dtype=float)
    n = len(arr)
    if n == 0:
        return 0.0, 0
    if n < cfg.min_sample_size:
        return float(np.median(arr)), n

    q1, q3 = np.percentile(arr, [25, 75])
    iqr = q3 - q1
    low = q1 - cfg.iqr_multiplier * iqr
    high = q3 + cfg.iqr_multiplier * iqr
    filtered = arr[(arr >= low) & (arr <= high)]
    if len(filtered) < max(3, cfg.min_sample_size // 2) and cfg.use_percentile_fallback:
        pl, ph = np.percentile(arr, [cfg.percentile_low, cfg.percentile_high])
        filtered = arr[(arr >= pl) & (arr <= ph)]
    if len(filtered) == 0:
        filtered = arr
    return float(np.median(filtered)), len(filtered)


def likes_multiplier(likes: int | None, cfg: ValuationConfig) -> float:
    if likes is None or likes <= 0:
        return 1.0
    bump = math.log1p(likes) * cfg.likes_log_scale
    return float(min(cfg.likes_cap_multiplier, 1.0 + bump))


def confidence_score(sample_size: int, spread_ratio: float) -> float:
    """spread_ratio ~ IQR/median of pool; lower spread and larger n => higher confidence."""
    if sample_size <= 0:
        return 0.0
    size_part = min(1.0, math.log1p(sample_size) / math.log1p(50))
    spread_part = max(0.0, 1.0 - min(1.0, spread_ratio))
    return float(0.5 * size_part + 0.5 * spread_part)


def estimate_listing_value(
    pool_prices_cents: Sequence[int],
    likes: int | None,
    brand: BrandInfo,
    condition: str | None,
    cfg: ValuationConfig,
    fallback_price_cents: int = 0,
) -> ValuationResult:
    median, used_n = robust_median_cents(pool_prices_cents, cfg)
    arr = np.array([p for p in pool_prices_cents if p and p > 0], dtype=float)
    spread_ratio = 0.5
    if len(arr) >= 4:
        q1, q3 = np.percentile(arr, [25, 75])
        med = np.median(arr)
        spread_ratio = float((q3 - q1) / med) if med > 0 else 1.0

    conf = confidence_score(used_n, spread_ratio)

    base = median if median > 0 else float(fallback_price_cents or 0)
    adjusted = (
        base
        * brand.multiplier
        * _condition_multiplier(condition)
        * likes_multiplier(likes, cfg)
    )
    return ValuationResult(
        estimated_value_cents=adjusted,
        confidence=conf,
        baseline_median_cents=median,
        sample_size=used_n,
    )


def prices_series_from_observations(rows: list) -> pd.Series:
    """Rows with price_cents column (e.g. sqlite Row as dict)."""
    if not rows:
        return pd.Series(dtype=int)
    vals = []
    for r in rows:
        p = r["price_cents"] if hasattr(r, "keys") else r[2]
        if p:
            vals.append(int(p))
    return pd.Series(vals)
