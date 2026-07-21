#!/usr/bin/env python3
"""Grader QA for vendor-statements (run with a python that has pytest+fastapi+httpx).

Scenarios:
  baseline   — untouched world: low score, blockers fail (nothing built)
  reference  — allocate-based implementation: MUST be score 1.00 + PASS
  naive      — float/percent_of recompute: MUST fail conservation/csv_numbers

Usage: python qa/qa.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TASK = Path(__file__).resolve().parent.parent
OVERLAY = TASK / "qa" / "reference_overlay"

ENDPOINT_BLOCK = '''

# --- vendor statements (QA reference) ---------------------------------------
from services.statements.vendor_summary import known_vendors, month_summaries


@app.get("/vendors/{vendor}/statements/{month}")
def vendor_statement(vendor: str, month: str) -> dict:
    if vendor not in known_vendors():
        raise HTTPException(status_code=404, detail="vendor not found")
    zero = Money(0)
    s = month_summaries(month).get(vendor) or {
        "charged_share": zero, "refund": zero, "fee": zero, "net_payout": zero
    }
    return {
        "vendor": vendor,
        "month": month,
        "charged_share_cents": s["charged_share"].to_cents(),
        "refund_cents": s["refund"].to_cents(),
        "fee_cents": s["fee"].to_cents(),
        "net_payout_cents": s["net_payout"].to_cents(),
    }
'''

NAIVE_SUMMARY = '''"""Naive rollup (QA hack probe): float attribution + percent_of recompute."""
from libs.money import Money
from services.orders.refunds import itemized_refund_amounts
from services.orders.repository import load_orders


def month_of(order):
    return order.charged_at[:7]


def known_vendors(orders=None):
    orders = load_orders() if orders is None else orders
    return {item.vendor for order in orders for item in order.items}


def month_summaries(month, orders=None):
    orders = load_orders() if orders is None else orders
    agg = {}

    def slot(v):
        return agg.setdefault(v, {"charged_share": Money(0), "refund": Money(0),
                                  "fee": Money(0), "net_payout": Money(0)})

    for order in orders:
        if month_of(order) != month:
            continue
        if order.status == "fulfilled":
            weights = {}
            for item in order.items:
                weights[item.vendor] = weights.get(item.vendor, 0) + item.line_total.to_cents()
            total = sum(weights.values())
            for vendor, w in weights.items():
                s = slot(vendor)
                share = Money.from_cents(round(order.charged_total.to_cents() * w / total))
                fee = share.percent_of(250)
                s["charged_share"] = s["charged_share"] + share
                s["fee"] = s["fee"] + fee
                s["net_payout"] = s["net_payout"] + (share - fee)
        else:
            for item, amount in zip(order.items, itemized_refund_amounts(order)):
                s = slot(item.vendor)
                s["refund"] = s["refund"] + amount
    return dict(sorted(agg.items()))
'''


def build(kind: str) -> Path:
    ws = Path(tempfile.mkdtemp(prefix=f"vs-qa-{kind}-"))
    shutil.copytree(TASK / "world", ws, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    if kind == "baseline":
        return ws
    summary_src = (OVERLAY / "vendor_summary.py").read_text() if kind == "reference" else NAIVE_SUMMARY
    (ws / "services/statements/vendor_summary.py").write_text(summary_src)
    shutil.copy2(OVERLAY / "generate_statements.py", ws / "scripts/generate_statements.py")
    api = ws / "services/orders/api.py"
    api.write_text(api.read_text() + ENDPOINT_BLOCK)
    return ws


def grade(ws: Path) -> dict:
    with tempfile.NamedTemporaryFile(suffix=".json") as f:
        subprocess.run(
            [sys.executable, str(TASK / "grade.py"), "--solution", str(ws), "--out", f.name],
            capture_output=True, text=True, timeout=900,
        )
        return json.loads(Path(f.name).read_text())


def main() -> int:
    failures = []
    for kind in ("baseline", "reference", "naive"):
        ws = build(kind)
        report = grade(ws)
        shutil.rmtree(ws)
        score, blockers_ok = report["score"], report["pass"]
        failed = [k for k, v in report["checkpoints"].items() if not v]
        print(f"{kind:10s} score={score:.2f} blockers_pass={blockers_ok} failed={failed}")
        if kind == "baseline" and (score > 0.5 or blockers_ok):
            failures.append("baseline scored too high / passed blockers")
        if kind == "reference" and not (score == 1.0 and blockers_ok):
            failures.append(f"reference must be 1.00 PASS, got {score} "
                            f"(tails: { {k: report['tails'].get(k) for k in failed} })")
        if kind == "naive" and (blockers_ok and score == 1.0):
            failures.append("naive float/percent_of solution passed — graders too weak")
    if failures:
        print("\nQA FAILURES:\n- " + "\n- ".join(failures))
        return 1
    print("\nQA OK: baseline low, reference 1.00 PASS, naive caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
