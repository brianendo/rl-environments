"""Checkout page rendering (pure; no web framework dependencies).

Displays what the customer sees before confirming: line items, discount,
charged total, and the ESTIMATED platform fee. Estimates are conservative
by policy — see docs/accounting.md ("Estimates vs. ledger lines").
"""
from __future__ import annotations

from services.orders.models import Order
from services.orders.pricing import fee_preview


def render_checkout(order: Order) -> str:
    lines = "".join(
        f"<tr><td>{item.sku}</td><td>{item.vendor}</td><td>{item.price}</td>"
        f"<td>{item.qty}</td></tr>"
        for item in order.items
    )
    estimated_fee = fee_preview(order.charged_total)
    return f"""<!doctype html>
<html><head><title>Checkout — {order.id}</title></head>
<body>
<h1>Order {order.id}</h1>
<table>
<tr><th>Item</th><th>Vendor</th><th>Price</th><th>Qty</th></tr>
{lines}
</table>
<p>Subtotal: {order.subtotal}</p>
<p>Discount: {order.discount}</p>
<p><strong>Total charged: {order.charged_total}</strong></p>
<p>Estimated platform fee: {estimated_fee}</p>
<p class="fine-print">Fee shown is an estimate; the final fee appears on
your statement.</p>
</body></html>"""
