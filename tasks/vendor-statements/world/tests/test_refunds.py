from libs.money import Money
from services.orders.models import LineItem, Order
from services.orders.refunds import refund_for_cancellation


def test_no_refund_when_everything_already_shipped():
    order = Order(
        id="T-1",
        status="cancelled",
        items=[
            LineItem(sku="A", vendor="northmill", price=Money.from_cents(400), shipped=True),
            LineItem(sku="B", vendor="atlaswares", price=Money.from_cents(400), shipped=True),
        ],
    )
    assert refund_for_cancellation(order) == Money(0)


def test_refund_skips_shipped_items_on_clean_split():
    # No discount, even prices: allocation is exact, one item shipped.
    order = Order(
        id="T-2",
        status="cancelled",
        items=[
            LineItem(sku="A", vendor="northmill", price=Money.from_cents(500), shipped=True),
            LineItem(sku="B", vendor="atlaswares", price=Money.from_cents(500)),
        ],
    )
    assert refund_for_cancellation(order) == Money(500)
