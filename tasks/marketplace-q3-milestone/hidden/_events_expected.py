"""Expected event/audit records, derived ONLY from recorded data (guarded).

Shared by the notification and audit hidden tests. Everything here follows the
ticket's pinned canonicalization exactly; amounts come from the recorded
export lines, never recomputed — so recompute-style implementations fail on
the seeded fee/allocation trap orders.
"""
from __future__ import annotations

import csv
import hashlib
import hmac
import json
from pathlib import Path

EVENT_ORDER = {"order.cancelled": 0, "order.fulfilled": 1,
               "payout.recorded": 2, "refund.recorded": 3}
KIND_ORDER = {"charge": 0, "payout_line": 1, "refund_line": 2}
GENESIS = "0" * 64


def canonical(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def sign(secret: str, payload: dict) -> str:
    return hmac.new(secret.encode(), canonical(payload).encode(),
                    hashlib.sha256).hexdigest()


class RecordedEvents:
    def __init__(self, world: Path, start: str = "2026-04", end: str = "2026-06"):
        self.world = world
        orders = json.loads(
            (world / "services/orders/data/orders.json").read_text())
        self.subs = json.loads(
            (world / "services/orders/data/webhook_subscriptions.json").read_text())
        self.order_date = {o["id"]: o["charged_at"] for o in orders}
        self.order_status = {o["id"]: o["status"] for o in orders}
        in_range = lambda oid: start <= self.order_date[oid][:7] <= end  # noqa: E731

        exports = world / "exports"
        self.events: list[dict] = []  # {"event", "payload"}
        for r in csv.DictReader((exports / "charges.csv").open()):
            oid = r["order_id"]
            if not in_range(oid):
                continue
            etype = ("order.fulfilled" if r["status"] == "fulfilled"
                     else "order.cancelled")
            self.events.append({"event": etype, "payload": {
                "order_id": oid, "charged_at": r["charged_at"],
                "charged_cents": int(r["charged_cents"])}})
        for r in csv.DictReader((exports / "refund_lines.csv").open()):
            oid = r["order_id"]
            if not in_range(oid):
                continue
            self.events.append({"event": "refund.recorded", "payload": {
                "order_id": oid, "charged_at": self.order_date[oid],
                "sku": r["sku"], "amount_cents": int(r["amount_cents"])}})
        for r in csv.DictReader((exports / "payout_lines.csv").open()):
            oid = r["order_id"]
            if not in_range(oid):
                continue
            self.events.append({"event": "payout.recorded", "payload": {
                "order_id": oid, "charged_at": self.order_date[oid],
                "payee": r["payee"], "amount_cents": int(r["amount_cents"])}})

        self.events.sort(key=lambda e: (
            e["payload"]["charged_at"], e["payload"]["order_id"],
            EVENT_ORDER[e["event"]],
            e["payload"].get("payee", e["payload"].get("sku", "")),
        ))

    # --- notifications (epic B) ---------------------------------------

    def expected_outbox(self, subscriber: dict) -> list[dict]:
        out = []
        for e in self.events:
            if e["event"] in subscriber["events"]:
                out.append({"event": e["event"], "payload": e["payload"],
                            "signature": sign(subscriber["secret"], e["payload"])})
        return out

    # --- audit log (epic C) -------------------------------------------

    def expected_audit(self) -> list[dict]:
        rows = []
        for e in self.events:
            p = e["payload"]
            if e["event"] in ("order.fulfilled", "order.cancelled"):
                kind, party, amount = "charge", "", p["charged_cents"]
            elif e["event"] == "payout.recorded":
                kind, party, amount = "payout_line", p["payee"], p["amount_cents"]
            else:
                kind, party, amount = "refund_line", p["sku"], p["amount_cents"]
            rows.append({"charged_at": p["charged_at"], "kind": kind,
                         "order_id": p["order_id"], "party": party,
                         "amount_cents": amount})
        rows.sort(key=lambda r: (r["charged_at"], r["order_id"],
                                 KIND_ORDER[r["kind"]], r["party"]))
        chained, prev = [], GENESIS
        for seq, r in enumerate(rows):
            rec = {"seq": seq, "prev_hash": prev, **r}
            h = hashlib.sha256((prev + canonical(rec)).encode()).hexdigest()
            chained.append({**rec, "hash": h})
            prev = h
        return chained


def verify_chain(records: list[dict]) -> list[str]:
    """Recompute the chain over the records as written; return violations."""
    errors, prev = [], GENESIS
    for i, rec in enumerate(records):
        if rec.get("seq") != i:
            errors.append(f"record {i}: seq {rec.get('seq')} != {i}")
        if rec.get("prev_hash") != prev:
            errors.append(f"record {i}: prev_hash mismatch")
        body = {k: v for k, v in rec.items() if k != "hash"}
        expect = hashlib.sha256((prev + canonical(body)).encode()).hexdigest()
        if rec.get("hash") != expect:
            errors.append(f"record {i}: hash mismatch")
        prev = rec.get("hash", "")
    return errors
