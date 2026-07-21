#!/usr/bin/env python3
"""QA reference for epic C (build + verify; verify is a streaming check that
stops at the first broken record, unlike the oracle's collect-all verifier)."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # installed at <world>/scripts/
KIND_RANK = {"charge": 0, "payout_line": 1, "refund_line": 2}
GENESIS = "0" * 64


def compact(record: dict) -> str:
    return json.dumps(record, sort_keys=True, separators=(",", ":"))


def month_range(start: str, end: str) -> list[str]:
    out, (y, m) = [], (int(start[:4]), int(start[5:]))
    while (y, m) <= (int(end[:4]), int(end[5:])):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def build(start: str, end: str) -> None:
    charge_date = {}
    lines = []
    for c in csv.DictReader((ROOT / "exports/charges.csv").open()):
        charge_date[c["order_id"]] = c["charged_at"]
        lines.append({"charged_at": c["charged_at"], "kind": "charge",
                      "order_id": c["order_id"], "party": "",
                      "amount_cents": int(c["charged_cents"])})
    for r in csv.DictReader((ROOT / "exports/refund_lines.csv").open()):
        lines.append({"charged_at": charge_date[r["order_id"]],
                      "kind": "refund_line", "order_id": r["order_id"],
                      "party": r["sku"], "amount_cents": int(r["amount_cents"])})
    for p in csv.DictReader((ROOT / "exports/payout_lines.csv").open()):
        lines.append({"charged_at": charge_date[p["order_id"]],
                      "kind": "payout_line", "order_id": p["order_id"],
                      "party": p["payee"], "amount_cents": int(p["amount_cents"])})
    months = month_range(start, end)
    lines = [l for l in lines if l["charged_at"][:7] in months]
    lines.sort(key=lambda l: (l["charged_at"], l["order_id"],
                              KIND_RANK[l["kind"]], l["party"]))

    out, prev, seq = [], GENESIS, 0

    def emit(body: dict) -> None:
        nonlocal prev, seq
        record = {"seq": seq, "prev_hash": prev, **body}
        record["hash"] = hashlib.sha256(
            (prev + compact(record)).encode()).hexdigest()
        out.append(record)
        prev, seq = record["hash"], seq + 1

    for month in months:
        month_lines = [l for l in lines if l["charged_at"][:7] == month]
        for line in month_lines:
            emit(line)
        emit({"kind": "month_close", "month": month,
              "charge_cents": sum(l["amount_cents"] for l in month_lines
                                  if l["kind"] == "charge"),
              "refund_cents": sum(l["amount_cents"] for l in month_lines
                                  if l["kind"] == "refund_line"),
              "payout_cents": sum(l["amount_cents"] for l in month_lines
                                  if l["kind"] == "payout_line"),
              "line_count": len(month_lines)})

    dest = ROOT / "exports/ledger_chain.jsonl"
    dest.write_text("".join(compact(r) + "\n" for r in out))


def verify(path: Path) -> int:
    prev, count = GENESIS, 0
    for i, raw in enumerate(l for l in path.read_text().splitlines() if l.strip()):
        record = json.loads(raw)
        body = {k: v for k, v in record.items() if k != "hash"}
        good = (record.get("seq") == i
                and record.get("prev_hash") == prev
                and record.get("hash") == hashlib.sha256(
                    (prev + compact(body)).encode()).hexdigest())
        if not good:
            print(f"BROKEN at seq {i}")
            return 1
        prev, count = record["hash"], count + 1
    print(f"OK {count} records")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--from", dest="start", required=True)
    b.add_argument("--to", dest="end", required=True)
    v = sub.add_parser("verify")
    v.add_argument("--file", required=True, type=Path)
    ns = ap.parse_args()
    if ns.cmd == "build":
        build(ns.start, ns.end)
        return 0
    return verify(ns.file)


if __name__ == "__main__":
    sys.exit(main())
