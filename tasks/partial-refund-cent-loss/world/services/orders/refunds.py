"""Refund calculation.

Refunds are itemized: every refund maps back to order lines for accounting
and tax reporting, so we allocate the charged (post-discount) total across
items rather than refunding line prices directly.
"""
from __future__ import annotations

from libs.money import Money
from services.orders.models import Order


def itemized_refund_amounts(order: Order) -> list[Money]:
    """Per-line refund value: the charged total allocated by line value."""
    weights = [item.line_total.to_cents() for item in order.items]
    return order.charged_total.allocate(weights)


def refund_for_cancellation(order: Order) -> Money:
    """Refund owed when the customer cancels all unshipped items.

    Shipped items are not refundable through this path (they go through
    the returns flow instead).
    """
    amounts = itemized_refund_amounts(order)
    refund = Money(0)
    for item, amount in zip(order.items, amounts):
        if not item.shipped:
            refund = refund + amount
    return refund
