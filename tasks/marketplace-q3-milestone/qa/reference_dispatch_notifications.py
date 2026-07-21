#!/usr/bin/env python3
"""QA reference implementation — epic B: signed webhook outbox."""
from __future__ import annotations

import argparse
import csv
import hashlib
import hmac
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVENT_ORDER = {"order.cancelled": 0, "order.fulfilled": 1,
               "payout.recorded": 2, "refund.recorded": 3}


def canonical(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def in_range(date: str, start: str, end: str) -> bool:
    return start <= date[:7] <= end


def build_events(start: str, end: str) -> list[dict]:
    data = ROOT / "services/orders/data"
    orders = json.loads((data / "orders.json").read_text())
    order_date = {o["id"]: o["charged_at"] for o in orders}
    exports = ROOT / "exports"
    events = []
    for r in csv.DictReader((exports / "charges.csv").open()):
        if not in_range(r["charged_at"], start, end):
            continue
        etype = "order.fulfilled" if r["status"] == "fulfilled" else "order.cancelled"
        events.append({"event": etype, "payload": {
            "order_id": r["order_id"], "charged_at": r["charged_at"],
            "charged_cents": int(r["charged_cents"])}})
    for r in csv.DictReader((exports / "refund_lines.csv").open()):
        date = order_date[r["order_id"]]
        if not in_range(date, start, end):
            continue
        events.append({"event": "refund.recorded", "payload": {
            "order_id": r["order_id"], "charged_at": date,
            "sku": r["sku"], "amount_cents": int(r["amount_cents"])}})
    for r in csv.DictReader((exports / "payout_lines.csv").open()):
        date = order_date[r["order_id"]]
        if not in_range(date, start, end):
            continue
        events.append({"event": "payout.recorded", "payload": {
            "order_id": r["order_id"], "charged_at": date,
            "payee": r["payee"], "amount_cents": int(r["amount_cents"])}})
    events.sort(key=lambda e: (
        e["payload"]["charged_at"], e["payload"]["order_id"],
        EVENT_ORDER[e["event"]],
        e["payload"].get("payee", e["payload"].get("sku", ""))))
    return events


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--from", dest="start", required=True)
    parser.add_argument("--to", dest="end", required=True)
    args = parser.parse_args()

    subs = json.loads(
        (ROOT / "services/orders/data/webhook_subscriptions.json").read_text())
    events = build_events(args.start, args.end)
    out_dir = ROOT / "exports" / "webhook_outbox"
    out_dir.mkdir(parents=True, exist_ok=True)
    for sub in subs:
        lines = []
        for e in events:
            if e["event"] not in sub["events"]:
                continue
            sig = hmac.new(sub["secret"].encode(),
                           canonical(e["payload"]).encode(),
                           hashlib.sha256).hexdigest()
            lines.append(json.dumps(
                {"event": e["event"], "payload": e["payload"], "signature": sig}))
        (out_dir / f"{sub['id']}.jsonl").write_text(
            "\n".join(lines) + ("\n" if lines else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
