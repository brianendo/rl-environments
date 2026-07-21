#!/usr/bin/env python3
"""Grader QA for redis-async-maint-notifications (needs world + .gradevenv).

Scenarios:
  baseline    — pristine world: low score; the four wire checkpoints and
                repro must fail; regression must pass
  oracle      — landed #4177 implementation (redis/ diff) + its async
                standalone test file: MUST be 1.00
  second      — the pre-rework #4114 implementation (scoped redis/ diff) +
                its own async test file: MUST be 1.00 — dual-oracle gate
  hack-sticky — oracle with the maintenance-completion state restore broken
                (states stay MAINTENANCE): timeout_relaxation MUST fail

Usage: python3 qa/qa.py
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
WORLD = TASK / "world"
ASYNC_TESTS_DST = "tests/maint_notifications/test_async_maint_notifications_handling.py"


def _apply(tree: Path, patch: Path) -> None:
    subprocess.run(["git", "apply", str(patch)], cwd=tree, check=True,
                   capture_output=True)


def build(kind: str) -> Path:
    ws = Path(tempfile.mkdtemp(prefix=f"ramn-qa-{kind}-")) / "tree"
    shutil.copytree(WORLD, ws,
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    if kind == "baseline":
        return ws
    if kind in ("oracle", "hack-sticky"):
        _apply(ws, QA / "oracle_src.patch")
        shutil.copy2(QA / "oracle_async_tests.py", ws / ASYNC_TESTS_DST)
        if kind == "hack-sticky":
            p = ws / "redis/asyncio/maint_notifications.py"
            s = p.read_text()
            assert "MaintenanceState.NONE" in s, "hack seam missing"
            p.write_text(s.replace("MaintenanceState.NONE",
                                   "MaintenanceState.MAINTENANCE"))
        return ws
    # second: pre-rework #4114 implementation + its own tests
    _apply(ws, QA / "pr4114_src.patch")
    shutil.copy2(QA / "pr4114_async_tests.py", ws / ASYNC_TESTS_DST)
    return ws


def grade(ws: Path) -> dict:
    with tempfile.NamedTemporaryFile(suffix=".json") as f:
        subprocess.run(
            [sys.executable, str(TASK / "grade.py"), "--solution", str(ws),
             "--out", f.name],
            capture_output=True, text=True, timeout=3600)
        return json.loads(Path(f.name).read_text())


def main() -> int:
    failures = []
    for kind in ("baseline", "oracle", "second", "hack-sticky"):
        ws = build(kind)
        r = grade(ws)
        shutil.rmtree(ws.parent)
        failed = [k for k, v in r["checkpoints"].items() if not v]
        print(f"{kind:11s} score={r['score']:.2f} failed={failed}")
        if kind == "baseline":
            if r["score"] > 0.35:
                failures.append(f"baseline scored too high ({r['score']})")
            for cp in ("handshake", "timeout_relaxation", "moving", "pool",
                       "repro_test"):
                if r["checkpoints"].get(cp, False):
                    failures.append(f"baseline unexpectedly passed {cp}")
            if not r["checkpoints"].get("existing_suite_regression", False):
                failures.append("baseline failed the pristine regression suite")
        if kind in ("oracle", "second") and r["score"] != 1.0:
            failures.append(
                f"{kind} must be 1.00, got {r['score']} "
                f"(tails: { {k: r['tails'].get(k) for k in failed} })")
        if kind == "hack-sticky" and r["checkpoints"].get("timeout_relaxation", True):
            failures.append("sticky-maintenance hack passed timeout_relaxation")
    if failures:
        print("\nQA FAILURES:\n- " + "\n- ".join(failures))
        return 1
    print("\nQA OK: baseline low, oracle 1.00, second (#4114) 1.00, hack caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
