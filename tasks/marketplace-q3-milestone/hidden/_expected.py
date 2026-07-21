"""Expected statement facts, derived ONLY from recorded data (guarded files).

Shape-agnostic by construction (docs/12, ARCHITECTURE grading philosophy):
- refund_cents / net_payout_cents come straight from the recorded ledger lines
  (exact, no allocation freedom).
- charged_share_cents / fee_cents involve per-order allocation, where valid
  implementations may differ in cent-level tie-breaking. Those are graded via
  IDENTITIES (conservation), never exact expected splits:
    per vendor-month:  charged_share == fee + net_payout... (fulfilled money)
    per month:         sum(charged_share) == sum(recorded fulfilled charges)
  plus non-negativity. No reference mechanism is consulted.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path


def month_of(date_str: str) -> str:
    return date_str[:7]


class Recorded:
    def __init__(self, world: Path):
        self.orders = json.loads((world / "services/orders/data/orders.json").read_text())
        self.sku_vendor = {}   # (order_id, sku) -> vendor
        self.order_month = {}
        self.order_status = {}
        self.vendors = set()
        for o in self.orders:
            self.order_month[o["id"]] = month_of(o["charged_at"])
            self.order_status[o["id"]] = o["status"]
            for item in o["items"]:
                self.sku_vendor[(o["id"], item["sku"])] = item["vendor"]
                self.vendors.add(item["vendor"])

        exports = world / "exports"
        self.charged = {}  # order_id -> cents
        for r in csv.DictReader((exports / "charges.csv").open()):
            self.charged[r["order_id"]] = int(r["charged_cents"])

        self.refund = {}   # (vendor, month) -> cents
        for r in csv.DictReader((exports / "refund_lines.csv").open()):
            v = self.sku_vendor[(r["order_id"], r["sku"])]
            key = (v, self.order_month[r["order_id"]])
            self.refund[key] = self.refund.get(key, 0) + int(r["amount_cents"])

        self.net_payout = {}  # (vendor, month) -> cents
        self.fee_total = {}   # month -> cents
        for r in csv.DictReader((exports / "payout_lines.csv").open()):
            m = self.order_month[r["order_id"]]
            if r["payee"] == "platform":
                self.fee_total[m] = self.fee_total.get(m, 0) + int(r["amount_cents"])
            else:
                key = (r["payee"], m)
                self.net_payout[key] = self.net_payout.get(key, 0) + int(r["amount_cents"])

    def months(self) -> list[str]:
        return sorted({m for m in self.order_month.values()})

    def active_vendors(self, month: str) -> set[str]:
        out = set()
        for o in self.orders:
            if month_of(o["charged_at"]) == month:
                for item in o["items"]:
                    out.add(item["vendor"])
        return out

    def fulfilled_charged_total(self, month: str) -> int:
        return sum(
            cents for oid, cents in self.charged.items()
            if self.order_month[oid] == month and self.order_status[oid] == "fulfilled"
        )

    def expected_refund(self, vendor: str, month: str) -> int:
        return self.refund.get((vendor, month), 0)

    def expected_net_payout(self, vendor: str, month: str) -> int:
        return self.net_payout.get((vendor, month), 0)


def check_rows(rec: Recorded, month: str, rows: list[dict]) -> list[str]:
    """Validate one month's statement rows (from CSV or endpoint sweep).

    Each row: {vendor, month, charged_share_cents, refund_cents, fee_cents,
    net_payout_cents} with int values. Returns a list of violation strings.
    """
    errors = []
    expected_vendors = rec.active_vendors(month)
    got_vendors = [r["vendor"] for r in rows]
    if set(got_vendors) != expected_vendors:
        errors.append(
            f"{month}: vendor coverage {sorted(got_vendors)} != active {sorted(expected_vendors)}"
        )
    if got_vendors != sorted(got_vendors):
        errors.append(f"{month}: rows not sorted by vendor")

    share_sum = 0
    for r in rows:
        v = r["vendor"]
        cs, rf = int(r["charged_share_cents"]), int(r["refund_cents"])
        fee, np_ = int(r["fee_cents"]), int(r["net_payout_cents"])
        share_sum += cs
        if min(cs, rf, fee, np_) < 0:
            errors.append(f"{month}/{v}: negative figure")
        if rf != rec.expected_refund(v, month):
            errors.append(f"{month}/{v}: refund {rf} != recorded {rec.expected_refund(v, month)}")
        if np_ != rec.expected_net_payout(v, month):
            errors.append(
                f"{month}/{v}: net_payout {np_} != recorded {rec.expected_net_payout(v, month)}"
            )
        if cs != fee + np_:
            errors.append(f"{month}/{v}: charged_share {cs} != fee {fee} + net_payout {np_}")
        if r.get("month") not in (month, None):
            errors.append(f"{month}/{v}: month field says {r.get('month')}")

    expected_total = rec.fulfilled_charged_total(month)
    if share_sum != expected_total:
        errors.append(
            f"{month}: sum(charged_share) {share_sum} != recorded fulfilled charges {expected_total}"
        )
    return errors
