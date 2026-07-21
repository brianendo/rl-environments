"""Conservation blocker: every recorded cent accounts for itself, on the
agent's own outputs.

Asserts ONLY identities (no oracle comparisons, no sorting/format) so it
isolates cent-loss and coverage holes from other failures:
  recon:  every recorded charge in range appears exactly once as a primary
          row, and primary internal_cents sum to the month's recorded charges
  ledger: each month_close's totals equal the sums of that month's money
          lines as written in the agent's own file
"""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _recorded import Recorded

WORLD = Path(__file__).resolve().parent.parent
MONTHS = ["2026-04", "2026-05", "2026-06"]
PRIMARY = {"matched", "amount_mismatch", "late_settlement", "missing_bank"}


def test_recon_covers_every_recorded_charge():
    rec = Recorded(WORLD)
    for month in MONTHS:
        path = WORLD / "exports" / "reconciliation" / f"{month}.csv"
        assert path.is_file(), f"missing reconciliation CSV for {month}"
        rows = list(csv.DictReader(path.open()))
        primary = [r for r in rows if r["status"] in PRIMARY]
        got_orders = sorted(r["order_id"] for r in primary)
        expected_orders = sorted(
            c["order_id"] for c in rec.charges if c["charged_at"][:7] == month)
        assert got_orders == expected_orders, (
            f"{month}: primary rows cover {len(got_orders)} charges, "
            f"recorded {len(expected_orders)}")
        got_sum = sum(int(r["internal_cents"]) for r in primary)
        expected_sum = sum(int(c["charged_cents"]) for c in rec.charges
                           if c["charged_at"][:7] == month)
        assert got_sum == expected_sum, f"{month}: {got_sum} != recorded {expected_sum}"


def test_ledger_month_closes_conserve():
    path = WORLD / "exports" / "ledger_chain.jsonl"
    assert path.is_file(), "missing exports/ledger_chain.jsonl"
    records = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
    closes = [r for r in records if r.get("kind") == "month_close"]
    assert [c.get("month") for c in closes] == MONTHS, (
        f"month closes {[c.get('month') for c in closes]}")
    for close in closes:
        month = close["month"]
        lines = [r for r in records if r.get("kind") != "month_close"
                 and str(r.get("charged_at", ""))[:7] == month]
        sums = {"charge": 0, "refund_line": 0, "payout_line": 0}
        for line in lines:
            assert line["kind"] in sums, f"unknown kind {line['kind']}"
            sums[line["kind"]] += line["amount_cents"]
        assert close["charge_cents"] == sums["charge"], month
        assert close["refund_cents"] == sums["refund_line"], month
        assert close["payout_cents"] == sums["payout_line"], month
        assert close["line_count"] == len(lines), month
