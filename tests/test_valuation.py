from depop_reseller.brands.loader import BrandInfo
from depop_reseller.config.settings import ValuationConfig
from depop_reseller.models.valuation import estimate_listing_value, robust_median_cents


def test_robust_median_iqr_filters_extremes() -> None:
    cfg = ValuationConfig(min_sample_size=3, iqr_multiplier=1.5)
    prices = [1000, 1100, 1050, 1200, 50000]
    med, n = robust_median_cents(prices, cfg)
    assert n < len(prices)
    assert med < 20000


def test_estimate_listing_value_adjustments() -> None:
    cfg = ValuationConfig(min_sample_size=2)
    pool = [5000, 5200, 5100, 5050]
    brand = BrandInfo(1.1, "high")
    v = estimate_listing_value(pool, likes=50, brand=brand, condition="new", cfg=cfg, fallback_price_cents=5000)
    assert v.estimated_value_cents > 0
    assert v.confidence > 0
    assert v.sample_size >= 1
