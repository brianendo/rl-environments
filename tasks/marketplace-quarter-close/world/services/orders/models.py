"""Core order domain objects."""
from __future__ import annotations

from dataclasses import dataclass, field

from libs.money import Money


@dataclass
class LineItem:
    sku: str
    vendor: str
    price: Money  # unit price
    qty: int = 1
    shipped: bool = False

    @property
    def line_total(self) -> Money:
        return self.price * self.qty


@dataclass
class Order:
    id: str
    items: list[LineItem] = field(default_factory=list)
    discount: Money = Money(0)  # order-level promo, applied to the whole order
    status: str = "fulfilled"  # "fulfilled" | "cancelled"
    charged_at: str = ""  # ISO date the customer was charged, e.g. "2026-04-17"

    @property
    def subtotal(self) -> Money:
        total = Money(0)
        for item in self.items:
            total = total + item.line_total
        return total

    @property
    def charged_total(self) -> Money:
        """What the customer was actually charged (post-discount)."""
        return self.subtotal - self.discount
