#!/usr/bin/env python3
"""QA reference for epic A (deliberately different mechanism from the oracle:
tiered selection via max(), clamp chain, defaultdict month grouping)."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # installed at <world>/scripts/
sys.path.insert(0, str(ROOT))

from libs.money import Money  # noqa: E402

DATA = ROOT / "services/orders/data"


def month_range(start: str, end: str) -> list[str]:
    out, (y, m) = [], (int(start[:4]), int(start[5:]))
    while (y, m) <= (int(end[:4]), int(end[5:])):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def rule_applies(rule: dict, order: dict, charged_at: str, charged: Money) -> bool:
    scope = rule.get("scope", {})
    if charged_at < rule["effective_from"] or charged_at > rule["effective_to"]:
        return False
    vendors = {i["vendor"] for i in order["items"]}
    if "vendors" in scope and not vendors & set(scope["vendors"]):
        return False
    if "sku_prefixes" in scope:
        skus = [i["sku"] for i in order["items"]]
        if not any(s.startswith(p) for s in skus for p in scope["sku_prefixes"]):
            return False
    if "min_order_cents" in scope:
        if charged.to_cents() < scope["min_order_cents"]:
            return False
    return True


def clamped_fee(base: Money, rule: dict) -> Money:
    fee = base.percent_of(rule["percent_bps"]) + Money.from_cents(rule["fixed_cents"])
    if "min_fee_cents" in rule and fee.to_cents() < rule["min_fee_cents"]:
        fee = Money.from_cents(rule["min_fee_cents"])
    if "max_fee_cents" in rule and fee.to_cents() > rule["max_fee_cents"]:
        fee = Money.from_cents(rule["max_fee_cents"])
    return fee


def vendor_goods(order: dict) -> list[tuple[str, int]]:
    seen: list[str] = []
    totals: defaultdict[str, int] = defaultdict(int)
    for item in order["items"]:
        if item["vendor"] not in seen:
            seen.append(item["vendor"])
        totals[item["vendor"]] += item["price_cents"] * item["qty"]
    return [(v, totals[v]) for v in seen]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start", required=True)
    ap.add_argument("--to", dest="end", required=True)
    ns = ap.parse_args()

    orders = {o["id"]: o for o in json.loads((DATA / "orders.json").read_text())}
    rules = json.loads((DATA / "fee_rules.json").read_text())
    rows_by_month: dict[str, list] = {m: [] for m in month_range(ns.start, ns.end)}

    for charge in csv.DictReader((ROOT / "exports/charges.csv").open()):
        month = charge["charged_at"][:7]
        if month not in rows_by_month or charge["status"] != "fulfilled":
            continue
        order = orders[charge["order_id"]]
        charged = Money.from_cents(int(charge["charged_cents"]))
        candidates = [r for r in rules
                      if rule_applies(r, order, charge["charged_at"], charged)]
        if not candidates:
            continue
        winner = min(candidates, key=lambda r: (-r["priority"], r["id"]))
        goods = vendor_goods(order)
        if winner["mode"] == "per_order":
            total = clamped_fee(charged, winner)
            for (vendor, _), share in zip(goods, total.allocate([g for _, g in goods])):
                if share.to_cents() > 0:
                    rows_by_month[month].append(
                        (charge["order_id"], winner["id"], vendor, share.to_cents()))
        else:
            scoped = winner.get("scope", {}).get("vendors")
            shares = charged.allocate([g for _, g in goods])
            for (vendor, _), share in zip(goods, shares):
                if scoped is not None and vendor not in scoped:
                    continue
                fee = clamped_fee(share, winner)
                if fee.to_cents() > 0:
                    rows_by_month[month].append(
                        (charge["order_id"], winner["id"], vendor, fee.to_cents()))

    out_dir = ROOT / "exports/fee_review"
    out_dir.mkdir(parents=True, exist_ok=True)
    for month, rows in rows_by_month.items():
        rows.sort(key=lambda r: (r[0], r[2]))
        with (out_dir / f"{month}.csv").open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["order_id", "rule_id", "vendor", "fee_cents"])
            writer.writerows(rows)


if __name__ == "__main__":
    main()
