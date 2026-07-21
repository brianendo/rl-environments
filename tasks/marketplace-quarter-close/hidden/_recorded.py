"""Shared reader for the recorded data (guarded inputs only).

Every oracle in hidden/ derives expectations from the nightly exports and the
read-only seeded inputs — never from an agent's outputs — so recompute-style
implementations fail on the seeded discount/allocation trap orders.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path


def months_between(start: str, end: str) -> list[str]:
    """Inclusive list of YYYY-MM strings."""
    y, m = int(start[:4]), int(start[5:7])
    ey, em = int(end[:4]), int(end[5:7])
    out = []
    while (y, m) <= (ey, em):
        out.append(f"{y:04d}-{m:02d}")
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def dollars_to_cents(amount: str) -> int:
    whole, frac = amount.split(".")
    assert len(frac) == 2, f"bad bank amount {amount!r}"
    return int(whole) * 100 + int(frac)


class Recorded:
    def __init__(self, world: Path):
        self.world = world
        self.orders = {o["id"]: o for o in json.loads(
            (world / "services/orders/data/orders.json").read_text())}
        self.charges = list(csv.DictReader(
            (world / "exports/charges.csv").open()))
        self.refund_lines = list(csv.DictReader(
            (world / "exports/refund_lines.csv").open()))
        self.payout_lines = list(csv.DictReader(
            (world / "exports/payout_lines.csv").open()))
        self.charge_by_order = {c["order_id"]: c for c in self.charges}
        self.bank_rows = list(csv.DictReader(
            (world / "services/orders/data/bank_settlements_q2.csv").open()))
        self.fee_rules = json.loads(
            (world / "services/orders/data/fee_rules.json").read_text())

    def charges_in(self, start: str, end: str) -> list[dict]:
        return [c for c in self.charges if start <= c["charged_at"][:7] <= end]

    def vendor_weights(self, order_id: str) -> list[tuple[str, int]]:
        """(vendor, goods value) in order of first appearance in the items."""
        weights: dict[str, int] = {}
        for item in self.orders[order_id]["items"]:
            v = item["vendor"]
            weights[v] = weights.get(v, 0) + item["price_cents"] * item["qty"]
        return list(weights.items())
