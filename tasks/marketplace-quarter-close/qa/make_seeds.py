#!/usr/bin/env python3
"""Generate the two seeded read-only inputs for marketplace-quarter-close.

Writes into world/services/orders/data/:
  fee_rules.json          — the proposed Q3 fee schedule (epic A input)
  bank_settlements_q2.csv — Paystream settlement file (epic B input), with
                            planted discrepancies (see PLANTS below)

Deterministic: no randomness, no timestamps. Idempotent by construction.
Run: python3 qa/make_seeds.py   (from the task directory)
"""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import date, timedelta
from pathlib import Path

TASK = Path(__file__).resolve().parent.parent
WORLD = TASK / "world"
DATA = WORLD / "services/orders/data"

# --- epic A: fee rules -------------------------------------------------------
# Designed against the 48 seeded orders so that (design_check.py verifies):
# every non-distractor rule wins somewhere, both modes run, min and max
# clamps bind, the R-310/R-315 priority tie occurs (id tie-break), and
# R-310's mid-range expiry visibly changes a June outcome.
FEE_RULES = [
    {
        "id": "R-050",
        "description": "Woodline flagship program (northmill trays, larger orders)",
        "priority": 95,
        "mode": "per_order",
        "effective_from": "2026-04-01",
        "effective_to": "2026-06-30",
        "scope": {"vendors": ["northmill"], "sku_prefixes": ["TRAY-"],
                  "min_order_cents": 1500},
        "percent_bps": 500,
        "fixed_cents": 0,
        "max_fee_cents": 150,
    },
    {
        "id": "R-310",
        "description": "Brightloom spring promo surcharge (ends mid-May)",
        "priority": 90,
        "mode": "per_vendor",
        "effective_from": "2026-04-01",
        "effective_to": "2026-05-15",
        "scope": {"vendors": ["brightloom"]},
        "percent_bps": 400,
        "fixed_cents": 10,
    },
    {
        "id": "R-315",
        "description": "Quarryfield heavy-goods handling (bowls, pebbles)",
        "priority": 90,
        "mode": "per_vendor",
        "effective_from": "2026-04-01",
        "effective_to": "2026-06-30",
        "scope": {"vendors": ["quarryfield"], "sku_prefixes": ["BOWL-", "PEBBLE-"]},
        "percent_bps": 300,
        "fixed_cents": 0,
        "min_fee_cents": 15,
    },
    {
        "id": "R-810",
        "description": "Fernco partnership rate (from May)",
        "priority": 85,
        "mode": "per_order",
        "effective_from": "2026-05-01",
        "effective_to": "2026-06-30",
        "scope": {"vendors": ["fernco"]},
        "percent_bps": 320,
        "fixed_cents": 0,
        "min_fee_cents": 20,
        "max_fee_cents": 90,
    },
    {
        "id": "R-205",
        "description": "Large-order flat program",
        "priority": 70,
        "mode": "per_order",
        "effective_from": "2026-04-01",
        "effective_to": "2026-06-30",
        "scope": {"min_order_cents": 2200},
        "percent_bps": 180,
        "fixed_cents": 40,
        "max_fee_cents": 120,
    },
    {
        "id": "R-500",
        "description": "June candle-order servicing fee",
        "priority": 88,
        "mode": "per_vendor",
        "effective_from": "2026-06-01",
        "effective_to": "2026-06-30",
        "scope": {"sku_prefixes": ["CANDLE-"]},
        "percent_bps": 0,
        "fixed_cents": 35,
    },
    {
        "id": "R-101",
        "description": "Baseline platform fee",
        "priority": 50,
        "mode": "per_order",
        "effective_from": "2026-04-01",
        "effective_to": "2026-06-30",
        "scope": {},
        "percent_bps": 250,
        "fixed_cents": 0,
        "min_fee_cents": 25,
    },
    {
        "id": "R-400",
        "description": "Mug program (superseded by baseline priority)",
        "priority": 40,
        "mode": "per_order",
        "effective_from": "2026-04-01",
        "effective_to": "2026-06-30",
        "scope": {"sku_prefixes": ["MUG-"]},
        "percent_bps": 150,
        "fixed_cents": 15,
    },
    {
        "id": "R-820",
        "description": "Legacy per-vendor servicing fee (superseded)",
        "priority": 30,
        "mode": "per_vendor",
        "effective_from": "2026-04-01",
        "effective_to": "2026-06-30",
        "scope": {},
        "percent_bps": 100,
        "fixed_cents": 5,
    },
]

# --- epic B: bank settlement plants -----------------------------------------
AMOUNT_MISMATCH = {"ORD-4004": 7, "ORD-5008": -100, "ORD-6014": 1}  # delta cents
LATE = {"ORD-4014": 5, "ORD-6005": 9}                               # lag days
MISSING = {"ORD-4006", "ORD-5009"}                                  # no txn at all
UNKNOWN = [("PAYSTREAM-9871", "2026-04-15", 2350),
           ("PAYSTREAM-9902", "2026-05-08", 1210),
           ("PAYSTREAM-9990", "2026-07-01", 4100)]  # settles after the range
# ORD-5013 trap: in-window WRONG-amount txn settles first; in-window exact
# txn settles later. Preference order picks the later one; "earliest settled"
# or "smallest txn_id" strategies pick the wrong one.
# ORD-6016: two exact in-window txns; earliest wins, other is a duplicate.
DUP_TRAP = "ORD-5013"
DUP_PLAIN = "ORD-6016"


def _lag(order_id: str) -> int:
    return int(hashlib.sha256(order_id.encode()).hexdigest(), 16) % 4


def build_bank_rows() -> list[dict]:
    charges = list(csv.DictReader((WORLD / "exports/charges.csv").open()))
    rows = []
    for c in charges:
        oid, cents = c["order_id"], int(c["charged_cents"])
        if oid in MISSING:
            continue
        charged = date.fromisoformat(c["charged_at"])
        ref = "PAYSTREAM-" + "".join(ch for ch in oid if ch.isdigit())
        lag = LATE.get(oid, _lag(oid))
        amount = cents + AMOUNT_MISMATCH.get(oid, 0)
        if oid == DUP_TRAP:
            rows.append({"settled_on": charged + timedelta(days=1),
                         "bank_ref": ref, "cents": cents + 100})
            rows.append({"settled_on": charged + timedelta(days=3),
                         "bank_ref": ref, "cents": cents})
            continue
        rows.append({"settled_on": charged + timedelta(days=lag),
                     "bank_ref": ref, "cents": amount})
        if oid == DUP_PLAIN:
            rows.append({"settled_on": charged + timedelta(days=lag + 1),
                         "bank_ref": ref, "cents": cents})
    for ref, settled, cents in UNKNOWN:
        rows.append({"settled_on": date.fromisoformat(settled),
                     "bank_ref": ref, "cents": cents})
    rows.sort(key=lambda r: (r["settled_on"], r["bank_ref"], r["cents"]))
    for i, r in enumerate(rows):
        r["txn_id"] = f"T-9{i + 101:03d}"
    return rows


def main() -> None:
    (DATA / "fee_rules.json").write_text(
        json.dumps(FEE_RULES, indent=2) + "\n")
    with (DATA / "bank_settlements_q2.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["txn_id", "settled_on", "bank_ref", "amount"])
        for r in build_bank_rows():
            w.writerow([r["txn_id"], r["settled_on"].isoformat(), r["bank_ref"],
                        f"{r['cents'] // 100}.{r['cents'] % 100:02d}"])
    print(f"wrote {DATA / 'fee_rules.json'}")
    print(f"wrote {DATA / 'bank_settlements_q2.csv'} "
          f"({len(build_bank_rows())} transactions)")


if __name__ == "__main__":
    main()
