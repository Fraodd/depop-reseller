from depop_reseller.brands.loader import BrandInfo
from depop_reseller.config.settings import DealConfig
from depop_reseller.models.deal_scoring import compute_deal_score


def test_high_underprice_raises_score() -> None:
    cfg = DealConfig()
    brand = BrandInfo(1.0, "high")
    d = compute_deal_score(
        list_price_cents=2000,
        estimated_value_cents=8000.0,
        likes=100,
        title="vintage rare jacket",
        updated_at_iso="2099-01-01T00:00:00+00:00",
        brand=brand,
        profit_cents=3000,
        roi_percent=50.0,
        cfg=cfg,
    )
    assert d.score >= 50.0
