"""Epic A oracle: expected fee-review rows, straight from the ticket's spec.

Uses the world's own Money.allocate for splits (the ticket pins policy splits
to it, weights in vendor first-appearance order), and the RECORDED charge as
every base — recompute-from-items implementations diverge on the 26 seeded
discount orders.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from _recorded import Recorded, months_between  # noqa: E402
from libs.money import Money  # noqa: E402


def _applies(rule: dict, order: dict, charge: dict) -> bool:
    day = charge["charged_at"]
    if not (rule["effective_from"] <= day <= rule["effective_to"]):
        return False
    scope = rule.get("scope", {})
    if "vendors" in scope and not any(
            i["vendor"] in scope["vendors"] for i in order["items"]):
        return False
    if "sku_prefixes" in scope and not any(
            i["sku"].startswith(p) for p in scope["sku_prefixes"]
            for i in order["items"]):
        return False
    if "min_order_cents" in scope and int(charge["charged_cents"]) < scope["min_order_cents"]:
        return False
    return True


def _clamp(fee: Money, rule: dict) -> Money:
    cents = fee.to_cents()
    if "min_fee_cents" in rule:
        cents = max(cents, rule["min_fee_cents"])
    if "max_fee_cents" in rule:
        cents = min(cents, rule["max_fee_cents"])
    return Money.from_cents(cents)


class FeeOracle:
    def __init__(self, world: Path, start: str = "2026-04", end: str = "2026-06"):
        self.rec = Recorded(world)
        self.start, self.end = start, end

    def winning_rule(self, order: dict, charge: dict) -> dict | None:
        applicable = [r for r in self.rec.fee_rules
                      if _applies(r, order, charge)]
        if not applicable:
            return None
        return sorted(applicable, key=lambda r: (-r["priority"], r["id"]))[0]

    def rows_for_order(self, order_id: str) -> list[tuple[str, str, str, int]]:
        order = self.rec.orders[order_id]
        charge = self.rec.charge_by_order[order_id]
        rule = self.winning_rule(order, charge)
        if rule is None:
            return []
        charged = Money.from_cents(int(charge["charged_cents"]))
        weights = self.rec.vendor_weights(order_id)
        rows = []
        if rule["mode"] == "per_order":
            fee = _clamp(charged.percent_of(rule["percent_bps"])
                         + Money.from_cents(rule["fixed_cents"]), rule)
            shares = fee.allocate([w for _, w in weights])
            for (vendor, _), share in zip(weights, shares):
                if share.to_cents():
                    rows.append((order_id, rule["id"], vendor, share.to_cents()))
        else:  # per_vendor
            shares = charged.allocate([w for _, w in weights])
            in_scope = rule.get("scope", {}).get("vendors")
            for (vendor, _), share in zip(weights, shares):
                if in_scope is not None and vendor not in in_scope:
                    continue
                fee = _clamp(share.percent_of(rule["percent_bps"])
                             + Money.from_cents(rule["fixed_cents"]), rule)
                if fee.to_cents():
                    rows.append((order_id, rule["id"], vendor, fee.to_cents()))
        return rows

    def expected_by_month(self) -> dict[str, list[tuple[str, str, str, int]]]:
        out: dict[str, list] = {m: [] for m in months_between(self.start, self.end)}
        for charge in self.rec.charges_in(self.start, self.end):
            if charge["status"] != "fulfilled":
                continue
            month = charge["charged_at"][:7]
            out[month].extend(self.rows_for_order(charge["order_id"]))
        for month in out:
            out[month].sort(key=lambda r: (r[0], r[2]))
        return out
