#!/usr/bin/env python3
"""Design discrimination report: do the seeds exercise every spec branch?

Checks (hard-fails if any is missing):
  A: every non-distractor rule wins >=1 order; distractors win 0; both modes
     run; min and max clamps bind somewhere; the R-310/R-315 priority tie
     occurs; R-310's expiry changes a post-May-15 brightloom outcome.
  B: every status occurs; the ORD-5013 trap resolves to the later txn.
  C: record count and per-month close totals are nonzero.
"""
from __future__ import annotations

import sys
from pathlib import Path

TASK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TASK / "hidden"))
sys.path.insert(0, str(TASK / "world"))

from _fees_expected import FeeOracle, _applies, _clamp  # noqa: E402
from _recon_expected import ReconOracle  # noqa: E402
from _chain_expected import ChainOracle  # noqa: E402
from libs.money import Money  # noqa: E402

WORLD = TASK / "world"
failures = []


def check(cond: bool, label: str):
    print(("  ok " if cond else "  MISSING ") + label)
    if not cond:
        failures.append(label)


# --- epic A ------------------------------------------------------------------
fo = FeeOracle(WORLD)
wins: dict[str, list[str]] = {}
ties = []
clamp_min, clamp_max = [], []
for charge in fo.rec.charges_in("2026-04", "2026-06"):
    if charge["status"] != "fulfilled":
        continue
    order = fo.rec.orders[charge["order_id"]]
    applicable = [r for r in fo.rec.fee_rules if _applies(r, order, charge)]
    rule = fo.winning_rule(order, charge)
    if rule is None:
        continue
    wins.setdefault(rule["id"], []).append(charge["order_id"])
    top = max(r["priority"] for r in applicable)
    if sum(1 for r in applicable if r["priority"] == top) > 1:
        ties.append((charge["order_id"], [r["id"] for r in applicable
                                          if r["priority"] == top]))
    charged = Money.from_cents(int(charge["charged_cents"]))
    if rule["mode"] == "per_order":
        raw = charged.percent_of(rule["percent_bps"]) + Money.from_cents(rule["fixed_cents"])
        clamped = _clamp(raw, rule)
        if clamped.to_cents() > raw.to_cents():
            clamp_min.append((charge["order_id"], rule["id"]))
        if clamped.to_cents() < raw.to_cents():
            clamp_max.append((charge["order_id"], rule["id"]))
    else:
        weights = fo.rec.vendor_weights(charge["order_id"])
        for (v, _), share in zip(weights, charged.allocate([w for _, w in weights])):
            raw = share.percent_of(rule["percent_bps"]) + Money.from_cents(rule["fixed_cents"])
            clamped = _clamp(raw, rule)
            if clamped.to_cents() > raw.to_cents():
                clamp_min.append((charge["order_id"], rule["id"], v))
            if clamped.to_cents() < raw.to_cents():
                clamp_max.append((charge["order_id"], rule["id"], v))

print("A: rule wins:", {k: len(v) for k, v in sorted(wins.items())})
for rid in ["R-050", "R-310", "R-315", "R-810", "R-205", "R-500", "R-101"]:
    check(rid in wins, f"rule {rid} wins somewhere")
for rid in ["R-400", "R-820"]:
    check(rid not in wins, f"distractor {rid} never wins")
check(bool(ties), f"priority tie occurs: {ties}")
check(bool(clamp_min), f"min clamp binds: {clamp_min[:3]}")
check(bool(clamp_max), f"max clamp binds: {clamp_max[:3]}")

# expiry evidence: a brightloom order after 05-15 won by something else
post_expiry = [
    c["order_id"] for c in fo.rec.charges_in("2026-05", "2026-06")
    if c["status"] == "fulfilled" and c["charged_at"] > "2026-05-15"
    and any(i["vendor"] == "brightloom"
            for i in fo.rec.orders[c["order_id"]]["items"])]
evid = [(oid, fo.winning_rule(fo.rec.orders[oid], fo.rec.charge_by_order[oid]))
        for oid in post_expiry]
check(any(r is not None and r["id"] != "R-310" for _, r in evid),
      f"post-expiry brightloom order won by non-R-310: "
      f"{[(o, r and r['id']) for o, r in evid]}")

months = fo.expected_by_month()
print("A: rows/month:", {m: len(v) for m, v in months.items()})

# --- epic B ------------------------------------------------------------------
ro = ReconOracle(WORLD)
rows = ro.expected_by_month()
counts: dict[str, int] = {}
for month_rows in rows.values():
    for r in month_rows:
        counts[r[2]] = counts.get(r[2], 0) + 1
print("B: status counts:", counts)
for status in ["matched", "amount_mismatch", "late_settlement",
               "missing_bank", "unknown_ref", "duplicate"]:
    check(counts.get(status, 0) > 0, f"status {status} occurs")

trap = [r for r in rows["2026-05"] if r[0] == "ORD-5013"]
print("B: ORD-5013 rows:", trap)
primary = [r for r in trap if r[2] != "duplicate"]
check(len(primary) == 1 and primary[0][2] == "matched"
      and primary[0][1] > [r for r in trap if r[2] == "duplicate"][0][1],
      "ORD-5013 primary is the LATER exact txn (matched), earlier one duplicate")

s = ro.expected_summary()
print("B: summary:", s)

# --- epic C ------------------------------------------------------------------
co = ChainOracle(WORLD)
records = co.expected_records()
closes = [r for r in records if r["kind"] == "month_close"]
print(f"C: {len(records)} records, closes:",
      [(c['month'], c['line_count'], c['charge_cents']) for c in closes])
check(len(closes) == 3 and all(c["line_count"] > 0 for c in closes),
      "3 month closes, all nonzero")

from _chain_expected import verify_chain  # noqa: E402
check(not verify_chain(records), "oracle chain verifies")

if failures:
    print("\nDESIGN CHECK FAILED:\n- " + "\n- ".join(failures))
    sys.exit(1)
print("\nDESIGN CHECK OK")
