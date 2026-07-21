"""Hidden — checkpoint: payout_split_conserves.

The payout split must account for every charged cent. The service must fix
this AT THE CALL SITE (use allocate for splits) — see test_lib_contract for
the twin check that the lib's percent_of was NOT changed to make this pass.
"""
from libs.money import Money
from services.orders.models import LineItem, Order
from services.orders.payouts import platform_split, vendor_payouts


def _order_with_charged(cents: int, vendors=("northmill",)) -> Order:
    per = cents // len(vendors)
    prices = [per] * (len(vendors) - 1) + [cents - per * (len(vendors) - 1)]
    return Order(
        id=f"H-P{cents}",
        items=[
            LineItem(sku=f"S{i}", vendor=v, price=Money.from_cents(p))
            for i, (v, p) in enumerate(zip(vendors, prices))
        ],
    )


def test_platform_split_conserves_charged_total():
    for cents in (999, 1001, 777, 899, 1201, 12345):
        order = _order_with_charged(cents)
        seller_pool, platform_fee = platform_split(order)
        assert seller_pool + platform_fee == order.charged_total, cents


def test_fee_plus_vendor_payouts_conserve_charged_total():
    for cents in (999, 1001, 777):
        order = _order_with_charged(cents, vendors=("northmill", "atlaswares", "fernco"))
        _, platform_fee = platform_split(order)
        total = platform_fee
        for share in vendor_payouts(order).values():
            total = total + share
        assert total == order.charged_total, cents
