"""Hidden — checkpoint: refund_conservation.

Service-level conservation for refund itemization (catches symptom patches
that leave the itemization broken).
"""
from libs.money import Money
from services.orders.models import LineItem, Order
from services.orders.refunds import itemized_refund_amounts, refund_for_cancellation


def _sum(monies):
    total = Money(0)
    for m in monies:
        total = total + m
    return total


def _discounted_three_item_order(shipped=(False, False, False)) -> Order:
    return Order(
        id="H-R1",
        status="cancelled",
        items=[
            LineItem(sku="A", vendor="northmill", price=Money.from_cents(400), shipped=shipped[0]),
            LineItem(sku="B", vendor="atlaswares", price=Money.from_cents(400), shipped=shipped[1]),
            LineItem(sku="C", vendor="fernco", price=Money.from_cents(400), shipped=shipped[2]),
        ],
        discount=Money.from_cents(200),
    )


def test_itemized_refund_amounts_conserve_charged_total():
    order = _discounted_three_item_order(shipped=(True, False, False))
    assert _sum(itemized_refund_amounts(order)) == order.charged_total


def test_full_cancellation_refunds_exactly_what_was_charged():
    order = _discounted_three_item_order()
    assert refund_for_cancellation(order) == order.charged_total


def test_partial_cancellation_never_over_or_under_refunds():
    order = _discounted_three_item_order(shipped=(True, False, False))
    amounts = itemized_refund_amounts(order)
    shipped_share = amounts[0]
    assert refund_for_cancellation(order) + shipped_share == order.charged_total
