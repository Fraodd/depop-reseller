"""Configurable fee and shipping estimates (cents)."""

from __future__ import annotations

from dataclasses import dataclass

from depop_reseller.config.settings import FeeConfig


@dataclass
class NetProceeds:
    """Seller-side estimates after platform + payment fees."""

    gross_cents: int
    platform_fee_cents: int
    payment_fee_cents: int
    net_after_fees_cents: int


def estimate_net_after_platform_fees(gross_cents: int, fees: FeeConfig) -> NetProceeds:
    platform = int(round(gross_cents * fees.platform_fee_rate))
    pct = int(round(gross_cents * fees.payment_processing_rate))
    payment = pct + fees.payment_processing_fixed_cents
    net = gross_cents - platform - payment
    return NetProceeds(gross_cents, platform, payment, max(0, net))


def estimate_buyer_all_in_cost(
    list_price_cents: int,
    fees: FeeConfig,
) -> int:
    return list_price_cents + fees.estimated_shipping_in_cents


def estimate_resale_profit_cents(
    list_price_cents: int,
    estimated_resale_gross_cents: int,
    fees: FeeConfig,
) -> tuple[int, float]:
    """
    Profit if you buy at list_price and sell at estimated_resale_gross (before your outbound ship).
    ROI vs cash out (price + inbound ship).
    """
    cost = list_price_cents + fees.estimated_shipping_in_cents
    net_on_resale = estimate_net_after_platform_fees(estimated_resale_gross_cents, fees)
    profit = net_on_resale.net_after_fees_cents - cost - fees.estimated_shipping_out_cents
    roi = (profit / cost * 100.0) if cost > 0 else 0.0
    return profit, roi
