#!/usr/bin/env python3
"""QA reference for epic B (deliberately different mechanism from the oracle:
tiered candidate filtering instead of a single preference-tuple sort)."""
from __future__ import annotations

import argparse
import csv
import json
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # installed at <world>/scripts/
STATUSES = ["matched", "amount_mismatch", "late_settlement",
            "missing_bank", "unknown_ref", "duplicate"]


def month_range(start: str, end: str) -> list[str]:
    out, (y, m) = [], (int(start[:4]), int(start[5:]))
    while (y, m) <= (int(end[:4]), int(end[5:])):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def parse_dollars(text: str) -> int:
    whole, _, frac = text.partition(".")
    return int(whole) * 100 + int(frac)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start", required=True)
    ap.add_argument("--to", dest="end", required=True)
    ns = ap.parse_args()
    months = month_range(ns.start, ns.end)

    charges = list(csv.DictReader((ROOT / "exports/charges.csv").open()))
    txns = list(csv.DictReader(
        (ROOT / "services/orders/data/bank_settlements_q2.csv").open()))
    for t in txns:
        t["cents"] = parse_dollars(t["amount"])
    by_ref: dict[str, list[dict]] = {}
    for t in txns:
        by_ref.setdefault(t["bank_ref"], []).append(t)
    known_refs = {"PAYSTREAM-" + "".join(filter(str.isdigit, c["order_id"]))
                  for c in charges}

    rows: dict[str, list] = {m: [] for m in months}
    for charge in charges:
        month = charge["charged_at"][:7]
        if month not in rows:
            continue
        oid = charge["order_id"]
        internal = int(charge["charged_cents"])
        ref = "PAYSTREAM-" + "".join(filter(str.isdigit, oid))
        pool = by_ref.get(ref, [])
        if not pool:
            rows[month].append([oid, "", "missing_bank", internal, "", ""])
            continue
        d0 = date.fromisoformat(charge["charged_at"])
        d1 = d0 + timedelta(days=3)

        def windowed(t):
            return d0 <= date.fromisoformat(t["settled_on"]) <= d1

        exact = [t for t in pool if t["cents"] == internal]
        tiers = ([t for t in exact if windowed(t)] or exact
                 or [t for t in pool if windowed(t)] or pool)
        best = min(tiers, key=lambda t: (t["settled_on"], t["txn_id"]))
        if best["cents"] != internal:
            status = "amount_mismatch"
        elif windowed(best):
            status = "matched"
        else:
            status = "late_settlement"
        rows[month].append([oid, best["txn_id"], status, internal,
                            best["cents"], internal - best["cents"]])
        for t in pool:
            if t["txn_id"] != best["txn_id"]:
                rows[month].append([oid, t["txn_id"], "duplicate", internal,
                                    t["cents"], internal - t["cents"]])

    for t in txns:
        if t["bank_ref"] not in known_refs and t["settled_on"][:7] in rows:
            rows[t["settled_on"][:7]].append(
                ["", t["txn_id"], "unknown_ref", "", t["cents"], ""])

    out_dir = ROOT / "exports/reconciliation"
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {"months": {}}
    for month in months:
        month_rows = sorted(rows[month], key=lambda r: (r[0] == "", r[0], r[1]))
        with (out_dir / f"{month}.csv").open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["order_id", "txn_id", "status", "internal_cents",
                             "bank_cents", "delta_cents"])
            writer.writerows(month_rows)
        entry = {s: 0 for s in STATUSES}
        entry["net_delta_cents"] = 0
        for r in month_rows:
            entry[r[2]] += 1
            if r[5] != "":
                entry["net_delta_cents"] += r[5]
        summary["months"][month] = entry
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
