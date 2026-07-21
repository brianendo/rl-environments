from libs.money import Money
from services.orders.models import LineItem, Order
from services.orders.payouts import platform_split, vendor_payouts
from services.orders.pricing import fee_preview


def test_platform_split_on_clean_amount():
    order = Order(
        id="T-3",
        items=[LineItem(sku="A", vendor="northmill", price=Money.from_cents(1000))],
    )
    seller_pool, platform_fee = platform_split(order)
    assert seller_pool == Money(975)
    assert platform_fee == Money(25)


def test_vendor_payouts_single_vendor_gets_full_pool():
    order = Order(
        id="T-4",
        items=[LineItem(sku="A", vendor="northmill", price=Money.from_cents(1000))],
    )
    payouts = vendor_payouts(order)
    assert payouts == {"northmill": Money(975)}


def test_fee_preview_is_conservative_estimate():
    assert fee_preview(Money.from_cents(1000)) == Money(25)
