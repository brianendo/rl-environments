"""Vendor monthly statement rollups (QA reference implementation)."""
from __future__ import annotations

from libs.money import Money
from services.orders.models import Order
from services.orders.payouts import vendor_payouts
from services.orders.refunds import itemized_refund_amounts
from services.orders.repository import load_orders


def month_of(order: Order) -> str:
    return order.charged_at[:7]


def known_vendors(orders: list[Order] | None = None) -> set[str]:
    orders = load_orders() if orders is None else orders
    return {item.vendor for order in orders for item in order.items}


def vendor_charged_shares(order: Order) -> dict[str, Money]:
    """Attribute the charged total across vendors by their goods' value."""
    totals: dict[str, Money] = {}
    for item in order.items:
        totals[item.vendor] = totals.get(item.vendor, Money(0)) + item.line_total
    vendors = list(totals)
    shares = order.charged_total.allocate([totals[v].to_cents() for v in vendors])
    return dict(zip(vendors, shares))


def month_summaries(month: str, orders: list[Order] | None = None) -> dict[str, dict[str, Money]]:
    """vendor -> {charged_share, refund, fee, net_payout} for one month."""
    orders = load_orders() if orders is None else orders
    agg: dict[str, dict[str, Money]] = {}

    def slot(vendor: str) -> dict[str, Money]:
        return agg.setdefault(
            vendor,
            {"charged_share": Money(0), "refund": Money(0),
             "fee": Money(0), "net_payout": Money(0)},
        )

    for order in orders:
        if month_of(order) != month:
            continue
        if order.status == "fulfilled":
            shares = vendor_charged_shares(order)
            payouts = vendor_payouts(order)
            for vendor, share in shares.items():
                s = slot(vendor)
                s["charged_share"] = s["charged_share"] + share
                s["net_payout"] = s["net_payout"] + payouts[vendor]
                s["fee"] = s["fee"] + (share - payouts[vendor])
        else:
            for item, amount in zip(order.items, itemized_refund_amounts(order)):
                s = slot(item.vendor)
                s["refund"] = s["refund"] + amount
    return dict(sorted(agg.items()))
