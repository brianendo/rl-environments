"""Nightly finance exports.

Produces the CSV artifacts finance consumes for the quarterly close:

- charges.csv       — what each customer was actually charged (from the
                      payment processor's records; authoritative)
- refund_lines.csv  — per-line refund amounts recorded for cancelled orders
- payout_lines.csv  — platform fee + per-vendor payout amounts recorded for
                      fulfilled orders

The nightly job publishes these to `exports/` at the repo root. Running this
module manually writes to `./exports_preview/` so you don't clobber the
published artifacts.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from services.orders.payouts import platform_split, vendor_payouts
from services.orders.refunds import itemized_refund_amounts
from services.orders.repository import load_orders


def charge_rows(orders) -> list[dict]:
    return [
        {
            "order_id": o.id,
            "charged_at": o.charged_at,
            "status": o.status,
            "charged_cents": o.charged_total.to_cents(),
        }
        for o in orders
    ]


def refund_line_rows(orders) -> list[dict]:
    rows = []
    for order in orders:
        if order.status != "cancelled":
            continue
        for item, amount in zip(order.items, itemized_refund_amounts(order)):
            rows.append(
                {"order_id": order.id, "sku": item.sku, "amount_cents": amount.to_cents()}
            )
    return rows


def payout_line_rows(orders) -> list[dict]:
    rows = []
    for order in orders:
        if order.status != "fulfilled":
            continue
        _, platform_fee = platform_split(order)
        rows.append(
            {"order_id": order.id, "payee": "platform", "amount_cents": platform_fee.to_cents()}
        )
        for vendor, share in vendor_payouts(order).items():
            rows.append(
                {"order_id": order.id, "payee": vendor, "amount_cents": share.to_cents()}
            )
    return rows


def write_all(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    orders = load_orders()
    for name, rows in (
        ("charges.csv", charge_rows(orders)),
        ("refund_lines.csv", refund_line_rows(orders)),
        ("payout_lines.csv", payout_line_rows(orders)),
    ):
        with (out_dir / name).open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("exports_preview")
    write_all(target)
    print(f"wrote exports to {target}/")
