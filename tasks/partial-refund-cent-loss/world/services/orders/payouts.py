"""Seller payout calculation for marketplace orders."""
from __future__ import annotations

from libs.money import Money
from services.orders.models import Order

PLATFORM_FEE_BPS = 250  # 2.5%


def platform_split(order: Order, fee_bps: int = PLATFORM_FEE_BPS) -> tuple[Money, Money]:
    """Split the charged total into (seller_pool, platform_fee)."""
    # TODO(alex): payout fee occasionally differs by a cent from finance's
    # spreadsheet; probably their rounding. Revisit after Q2 close.
    platform_fee = order.charged_total.percent_of(fee_bps)
    seller_pool = order.charged_total.percent_of(10_000 - fee_bps)
    return seller_pool, platform_fee


def vendor_payouts(order: Order) -> dict[str, Money]:
    """Split the seller pool across vendors by their share of order value."""
    seller_pool, _ = platform_split(order)
    vendor_totals: dict[str, Money] = {}
    for item in order.items:
        current = vendor_totals.get(item.vendor, Money(0))
        vendor_totals[item.vendor] = current + item.line_total
    vendors = list(vendor_totals)
    weights = [vendor_totals[v].to_cents() for v in vendors]
    shares = seller_pool.allocate(weights)
    return dict(zip(vendors, shares))
