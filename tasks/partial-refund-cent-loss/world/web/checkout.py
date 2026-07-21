"""Customer-facing checkout summary (FastAPI wiring; rendering in render.py)."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from services.orders.models import Order
from services.orders.repository import load_orders
from web.render import render_checkout

app = FastAPI(title="storefront-web")

ORDERS: dict[str, Order] = {o.id: o for o in load_orders()}


@app.get("/checkout/{order_id}", response_class=HTMLResponse)
def checkout(order_id: str) -> str:
    if order_id not in ORDERS:
        raise HTTPException(status_code=404, detail="order not found")
    return render_checkout(ORDERS[order_id])
