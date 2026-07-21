from services.orders.repository import load_orders
from web.render import render_checkout


def test_checkout_renders_order_summary():
    orders = {o.id: o for o in load_orders()}
    # ORD-4001: clean order, charged $10.00, fee preview $0.25
    html = render_checkout(orders["ORD-4001"])
    assert "ORD-4001" in html
    assert "Total charged: $10.00" in html
    assert "Estimated platform fee: $0.25" in html
    assert "estimate" in html  # fine print: previews are estimates by policy
