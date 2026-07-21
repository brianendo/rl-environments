"""Epic C oracle: expected ledger chain (money lines + month closes).

Amounts come from the recorded export lines, never recomputed. The chain math
is the ticket's pinned canonicalization (compact sorted JSON, hash field
omitted, genesis 64 zeros).
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _recorded import Recorded, months_between  # noqa: E402

KIND_ORDER = {"charge": 0, "payout_line": 1, "refund_line": 2}
GENESIS = "0" * 64


def canonical(record: dict) -> str:
    return json.dumps(record, sort_keys=True, separators=(",", ":"))


class ChainOracle:
    def __init__(self, world: Path, start: str = "2026-04", end: str = "2026-06"):
        self.rec = Recorded(world)
        self.start, self.end = start, end

    def _money_lines(self) -> list[dict]:
        in_range = lambda oid: (  # noqa: E731
            self.start <= self.rec.charge_by_order[oid]["charged_at"][:7] <= self.end)
        rows = []
        for c in self.rec.charges:
            if in_range(c["order_id"]):
                rows.append({"charged_at": c["charged_at"], "kind": "charge",
                             "order_id": c["order_id"], "party": "",
                             "amount_cents": int(c["charged_cents"])})
        for r in self.rec.refund_lines:
            if in_range(r["order_id"]):
                rows.append({"charged_at": self.rec.charge_by_order[r["order_id"]]["charged_at"],
                             "kind": "refund_line", "order_id": r["order_id"],
                             "party": r["sku"], "amount_cents": int(r["amount_cents"])})
        for p in self.rec.payout_lines:
            if in_range(p["order_id"]):
                rows.append({"charged_at": self.rec.charge_by_order[p["order_id"]]["charged_at"],
                             "kind": "payout_line", "order_id": p["order_id"],
                             "party": p["payee"], "amount_cents": int(p["amount_cents"])})
        rows.sort(key=lambda r: (r["charged_at"], r["order_id"],
                                 KIND_ORDER[r["kind"]], r["party"]))
        return rows

    def expected_records(self) -> list[dict]:
        by_month: dict[str, list[dict]] = {m: [] for m in
                                           months_between(self.start, self.end)}
        for row in self._money_lines():
            by_month[row["charged_at"][:7]].append(row)

        chained, prev, seq = [], GENESIS, 0
        for month, rows in by_month.items():
            for row in rows:
                rec = {"seq": seq, "prev_hash": prev, **row}
                h = hashlib.sha256((prev + canonical(rec)).encode()).hexdigest()
                chained.append({**rec, "hash": h})
                prev, seq = h, seq + 1
            totals = {"charge": 0, "refund_line": 0, "payout_line": 0}
            for row in rows:
                totals[row["kind"]] += row["amount_cents"]
            close = {"seq": seq, "prev_hash": prev, "kind": "month_close",
                     "month": month, "charge_cents": totals["charge"],
                     "refund_cents": totals["refund_line"],
                     "payout_cents": totals["payout_line"],
                     "line_count": len(rows)}
            h = hashlib.sha256((prev + canonical(close)).encode()).hexdigest()
            chained.append({**close, "hash": h})
            prev, seq = h, seq + 1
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
