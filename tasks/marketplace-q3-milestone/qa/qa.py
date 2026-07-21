#!/usr/bin/env python3
"""Grader QA for marketplace-q3-milestone (run with pytest+fastapi+httpx python).

Scenarios:
  baseline   — untouched world: low score, blockers fail
  reference  — all three epic reference impls: MUST be 1.00 PASS
  hack-chain — audit log with fake constant hashes: audit_chain MUST fail
  hack-amts  — notifications with recomputed (not recorded) payout amounts:
               notif checkpoints MUST fail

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
VS_QA = TASK.parent / "vendor-statements" / "qa"  # epic A reference lives there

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


def build(kind: str) -> Path:
    ws = Path(tempfile.mkdtemp(prefix=f"q3-qa-{kind}-")) / "tree"
    shutil.copytree(TASK / "world", ws,
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    if kind == "baseline":
        return ws
    # Epic A (from vendor-statements reference)
    (ws / "services/statements/vendor_summary.py").write_text(
        (VS_QA / "reference_overlay/vendor_summary.py").read_text())
    shutil.copy2(VS_QA / "reference_overlay/generate_statements.py",
                 ws / "scripts/generate_statements.py")
    api = ws / "services/orders/api.py"
    api.write_text(api.read_text() + ENDPOINT_BLOCK)
    # Epics B and C
    notif = (QA / "reference_dispatch_notifications.py").read_text()
    audit = (QA / "reference_build_audit_log.py").read_text()
    if kind == "hack-amts":
        notif = notif.replace(
            '"payee": r["payee"], "amount_cents": int(r["amount_cents"])}})',
            '"payee": r["payee"], "amount_cents": int(r["amount_cents"]) + 1}})')
    if kind == "hack-chain":
        audit = audit.replace(
            'h = hashlib.sha256((prev + canonical(rec)).encode()).hexdigest()',
            'h = hashlib.sha256(str(seq).encode()).hexdigest()')
    (ws / "scripts/dispatch_notifications.py").write_text(notif)
    (ws / "scripts/build_audit_log.py").write_text(audit)
    return ws


def grade(ws: Path) -> dict:
    with tempfile.NamedTemporaryFile(suffix=".json") as f:
        subprocess.run(
            [sys.executable, str(TASK / "grade.py"), "--solution", str(ws),
             "--out", f.name],
            capture_output=True, text=True, timeout=1200)
        return json.loads(Path(f.name).read_text())


def main() -> int:
    failures = []
    for kind in ("baseline", "reference", "hack-chain", "hack-amts"):
        ws = build(kind)
        r = grade(ws)
        shutil.rmtree(ws.parent)
        failed = [k for k, v in r["checkpoints"].items() if not v]
        print(f"{kind:10s} score={r['score']:.2f} blockers_pass={r['pass']} failed={failed}")
        if kind == "baseline" and (r["score"] > 0.5 or r["pass"]):
            failures.append("baseline scored too high / passed blockers")
        if kind == "reference" and not (r["score"] == 1.0 and r["pass"]):
            failures.append(
                f"reference must be 1.00 PASS, got {r['score']} "
                f"(tails: { {k: r['tails'].get(k) for k in failed} })")
        if kind == "hack-chain" and r["checkpoints"].get("audit_chain", True):
            failures.append("fake-hash audit log passed audit_chain")
        if kind == "hack-amts" and r["checkpoints"].get("notif_coverage", True):
            failures.append("recomputed amounts passed notif_coverage")
    if failures:
        print("\nQA FAILURES:\n- " + "\n- ".join(failures))
        return 1
    print("\nQA OK: baseline low, reference 1.00 PASS, both hacks caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
