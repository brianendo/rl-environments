"""Storefront API (minimal, in-memory; seeded from data/orders.json)."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException

from libs.money import Money
from services.orders.models import Order
from services.orders.repository import load_orders
from services.orders.payouts import platform_split, vendor_payouts
from services.orders.pricing import fee_preview
from services.orders.refunds import refund_for_cancellation

app = FastAPI(title="storefront")

ORDERS: dict[str, Order] = {o.id: o for o in load_orders()}


def _get(order_id: str) -> Order:
    if order_id not in ORDERS:
        raise HTTPException(status_code=404, detail="order not found")
    return ORDERS[order_id]


@app.get("/orders/{order_id}")
def get_order(order_id: str) -> dict:
    order = _get(order_id)
    return {
        "id": order.id,
        "status": order.status,
        "subtotal_cents": order.subtotal.to_cents(),
        "discount_cents": order.discount.to_cents(),
        "charged_total_cents": order.charged_total.to_cents(),
        "items": [
            {
                "sku": i.sku,
                "vendor": i.vendor,
                "price_cents": i.price.to_cents(),
                "qty": i.qty,
                "shipped": i.shipped,
            }
            for i in order.items
        ],
    }


@app.post("/orders/{order_id}/cancel")
def cancel_order(order_id: str) -> dict:
    order = _get(order_id)
    refund = refund_for_cancellation(order)
    return {"order_id": order.id, "refund_cents": refund.to_cents()}


@app.get("/orders/{order_id}/payouts")
def payouts(order_id: str) -> dict:
    order = _get(order_id)
    seller_pool, platform_fee = platform_split(order)
    return {
        "seller_pool_cents": seller_pool.to_cents(),
        "platform_fee_cents": platform_fee.to_cents(),
        "vendor_payout_cents": {v: m.to_cents() for v, m in vendor_payouts(order).items()},
    }


@app.get("/pricing/fee-preview")
def get_fee_preview(amount_cents: int) -> dict:
    preview = fee_preview(Money.from_cents(amount_cents))
    return {"amount_cents": amount_cents, "fee_preview_cents": preview.to_cents()}
