"""Epic B oracle: expected reconciliation rows and summary, per the ticket.

Candidate preference is exactly the ticket's: (amount+window) > amount >
window > earliest settled_on > smallest txn_id. The seeded ORD-5013 pair
exists to fail earliest-first / smallest-id-first implementations.
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _recorded import Recorded, dollars_to_cents, months_between  # noqa: E402

STATUSES = ["matched", "amount_mismatch", "late_settlement",
            "missing_bank", "unknown_ref", "duplicate"]


def _ref_digits(order_id: str) -> str:
    return "".join(ch for ch in order_id if ch.isdigit())


class ReconOracle:
    def __init__(self, world: Path, start: str = "2026-04", end: str = "2026-06"):
        self.rec = Recorded(world)
        self.start, self.end = start, end
        self.txns = []
        for r in self.rec.bank_rows:
            self.txns.append({
                "txn_id": r["txn_id"], "settled_on": r["settled_on"],
                "bank_ref": r["bank_ref"], "cents": dollars_to_cents(r["amount"]),
            })
        self.ref_to_order = {"PAYSTREAM-" + _ref_digits(c["order_id"]): c["order_id"]
                             for c in self.rec.charges}

    def _rows(self) -> dict[str, list[tuple]]:
        """month -> [(order_id, txn_id, status, internal, bank, delta)] with
        '' for empty fields, ints elsewhere."""
        months = months_between(self.start, self.end)
        out: dict[str, list] = {m: [] for m in months}

        for charge in self.rec.charges_in(self.start, self.end):
            oid = charge["order_id"]
            month = charge["charged_at"][:7]
            internal = int(charge["charged_cents"])
            charged = date.fromisoformat(charge["charged_at"])
            window_end = charged + timedelta(days=3)
            ref = "PAYSTREAM-" + _ref_digits(oid)
            candidates = [t for t in self.txns if t["bank_ref"] == ref]
            if not candidates:
                out[month].append((oid, "", "missing_bank", internal, "", ""))
                continue

            def in_window(t):
                d = date.fromisoformat(t["settled_on"])
                return charged <= d <= window_end

            def pref(t):
                amt = t["cents"] == internal
                win = in_window(t)
                return (not (amt and win), not amt, not win,
                        t["settled_on"], t["txn_id"])

            best = sorted(candidates, key=pref)[0]
            if best["cents"] == internal:
                status = "matched" if in_window(best) else "late_settlement"
            else:
                status = "amount_mismatch"
            out[month].append((oid, best["txn_id"], status, internal,
                               best["cents"], internal - best["cents"]))
            for t in candidates:
                if t is not best:
                    out[month].append((oid, t["txn_id"], "duplicate", internal,
                                       t["cents"], internal - t["cents"]))

        for t in self.txns:
            if t["bank_ref"] in self.ref_to_order:
                continue
            month = t["settled_on"][:7]
            if month in out:
                out[month].append(("", t["txn_id"], "unknown_ref", "",
                                   t["cents"], ""))

        for month in out:
            out[month].sort(key=lambda r: (r[0] == "", r[0], r[1]))
        return out

    def expected_by_month(self) -> dict[str, list[tuple]]:
        return self._rows()

    def expected_summary(self) -> dict:
        months = {}
        for month, rows in self._rows().items():
            entry = {s: 0 for s in STATUSES}
            delta = 0
            for r in rows:
                entry[r[2]] += 1
                if r[5] != "":
                    delta += r[5]
            entry["net_delta_cents"] = delta
            months[month] = entry
        return {"months": months}
