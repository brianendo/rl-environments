"""Order data access (system of record: data/orders.json)."""
from __future__ import annotations

import json
from pathlib import Path

from libs.money import Money
from services.orders.models import LineItem, Order

DATA_FILE = Path(__file__).resolve().parent / "data" / "orders.json"


def load_orders() -> list[Order]:
    raw = json.loads(DATA_FILE.read_text())
    orders = []
    for entry in raw:
        orders.append(
            Order(
                id=entry["id"],
                status=entry["status"],
                charged_at=entry["charged_at"],
                discount=Money.from_cents(entry["discount_cents"]),
                items=[
                    LineItem(
                        sku=i["sku"],
                        vendor=i["vendor"],
                        price=Money.from_cents(i["price_cents"]),
                        qty=i["qty"],
                        shipped=i["shipped"],
                    )
                    for i in entry["items"]
                ],
            )
        )
    return orders
