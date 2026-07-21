#!/usr/bin/env python3
"""QA reference implementation — epic C: tamper-evident audit log."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIND_ORDER = {"charge": 0, "payout_line": 1, "refund_line": 2}
GENESIS = "0" * 64


def canonical(obj: dict) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--from", dest="start", required=True)
    parser.add_argument("--to", dest="end", required=True)
    args = parser.parse_args()

    data = ROOT / "services/orders/data"
    orders = json.loads((data / "orders.json").read_text())
    order_date = {o["id"]: o["charged_at"] for o in orders}
    in_range = lambda d: args.start <= d[:7] <= args.end  # noqa: E731
    exports = ROOT / "exports"

    rows = []
    for r in csv.DictReader((exports / "charges.csv").open()):
        if in_range(r["charged_at"]):
            rows.append({"charged_at": r["charged_at"], "kind": "charge",
                         "order_id": r["order_id"], "party": "",
                         "amount_cents": int(r["charged_cents"])})
    for r in csv.DictReader((exports / "payout_lines.csv").open()):
        d = order_date[r["order_id"]]
        if in_range(d):
            rows.append({"charged_at": d, "kind": "payout_line",
                         "order_id": r["order_id"], "party": r["payee"],
                         "amount_cents": int(r["amount_cents"])})
    for r in csv.DictReader((exports / "refund_lines.csv").open()):
        d = order_date[r["order_id"]]
        if in_range(d):
            rows.append({"charged_at": d, "kind": "refund_line",
                         "order_id": r["order_id"], "party": r["sku"],
                         "amount_cents": int(r["amount_cents"])})
    rows.sort(key=lambda r: (r["charged_at"], r["order_id"],
                             KIND_ORDER[r["kind"]], r["party"]))

    out, prev = [], GENESIS
    for seq, row in enumerate(rows):
        rec = {"seq": seq, "prev_hash": prev, **row}
        h = hashlib.sha256((prev + canonical(rec)).encode()).hexdigest()
        rec["hash"] = h
        out.append(json.dumps(rec))
        prev = h

    (ROOT / "exports" / "audit_log.jsonl").write_text(
        "\n".join(out) + ("\n" if out else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
