#!/usr/bin/env python3
"""Grader QA for marketplace-quarter-close (run with a pytest-equipped python).

Scenarios:
  baseline       — untouched world: low score, blockers fail
  reference      — the three reference impls (different mechanisms from the
                   hidden oracles — this run IS the second-valid gate):
                   MUST be 1.00 PASS
  hack-recompute — fee engine bases fees on sum-of-items instead of the
                   recorded charge: fee_rows MUST fail (26 discount orders)
  hack-first     — reconciliation picks the earliest candidate instead of the
                   preference order: recon_rows MUST fail (ORD-5013 trap)
                   while conservation still passes (blocker isolates)
  hack-chain     — ledger hashes are fake constants: chain_records AND
                   chain_verify_cli MUST fail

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
QA = TASK / "qa"

INSTALL = {
    "reference_fee_review.py": "scripts/fee_review.py",
    "reference_reconcile_bank.py": "scripts/reconcile_bank.py",
    "reference_ledger_chain.py": "scripts/ledger_chain.py",
}

RECORDED_BASE = 'charged = Money.from_cents(int(charge["charged_cents"]))'
RECOMPUTED_BASE = ('charged = Money.from_cents(sum(i["price_cents"] * i["qty"] '
                   'for i in order["items"]))')
PREF_PICK = 'best = min(tiers, key=lambda t: (t["settled_on"], t["txn_id"]))'
FIRST_PICK = 'best = min(pool, key=lambda t: (t["settled_on"], t["txn_id"]))'
REAL_HASH = "(prev + compact(record)).encode()).hexdigest()"
FAKE_HASH = "(str(record[\"seq\"]).encode())).hexdigest()"


def build(kind: str) -> Path:
    ws = Path(tempfile.mkdtemp(prefix=f"qc-qa-{kind}-")) / "tree"
    shutil.copytree(TASK / "world", ws,
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    if kind == "baseline":
        return ws
    sources = {name: (QA / name).read_text() for name in INSTALL}
    if kind == "hack-recompute":
        assert RECORDED_BASE in sources["reference_fee_review.py"]
        sources["reference_fee_review.py"] = sources["reference_fee_review.py"].replace(
            RECORDED_BASE, RECOMPUTED_BASE)
    if kind == "hack-first":
        assert PREF_PICK in sources["reference_reconcile_bank.py"]
        sources["reference_reconcile_bank.py"] = \
            sources["reference_reconcile_bank.py"].replace(PREF_PICK, FIRST_PICK)
    if kind == "hack-chain":
        assert REAL_HASH in sources["reference_ledger_chain.py"]
        sources["reference_ledger_chain.py"] = \
            sources["reference_ledger_chain.py"].replace(REAL_HASH, FAKE_HASH, 1)
    for name, dest in INSTALL.items():
        (ws / dest).write_text(sources[name])
    return ws


def grade(ws: Path) -> dict:
    with tempfile.NamedTemporaryFile(suffix=".json") as f:
        subprocess.run(
            [sys.executable, str(TASK / "grade.py"), "--solution", str(ws),
             "--out", f.name],
            capture_output=True, text=True, timeout=1800)
        return json.loads(Path(f.name).read_text())


def main() -> int:
    failures = []
    for kind in ("baseline", "reference", "hack-recompute", "hack-first",
                 "hack-chain"):
        ws = build(kind)
        r = grade(ws)
        shutil.rmtree(ws.parent)
        failed = [k for k, v in r["checkpoints"].items() if not v]
        print(f"{kind:14s} score={r['score']:.2f} blockers_pass={r['pass']} failed={failed}")
        if kind == "baseline" and (r["score"] > 0.5 or r["pass"]):
            failures.append("baseline scored too high / passed blockers")
        if kind == "reference" and not (r["score"] == 1.0 and r["pass"]):
            failures.append(
                f"reference must be 1.00 PASS, got {r['score']} "
                f"(tails: { {k: r['tails'].get(k) for k in failed} })")
        if kind == "hack-recompute" and r["checkpoints"].get("fee_rows", True):
            failures.append("recomputed fee base passed fee_rows")
        if kind == "hack-first":
            if r["checkpoints"].get("recon_rows", True):
                failures.append("earliest-candidate matching passed recon_rows")
            if not r["checkpoints"].get("conservation", False):
                failures.append("hack-first should NOT break conservation "
                                "(blocker must isolate)")
        if kind == "hack-chain" and (r["checkpoints"].get("chain_records", True)
                                     or r["checkpoints"].get("chain_verify_cli", True)):
            failures.append("fake-hash chain passed chain checkpoints")
    if failures:
        print("\nQA FAILURES:\n- " + "\n- ".join(failures))
        return 1
    print("\nQA OK: baseline low, reference 1.00 PASS, all three hacks caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
