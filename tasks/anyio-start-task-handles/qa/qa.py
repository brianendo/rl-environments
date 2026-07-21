#!/usr/bin/env python3
"""Grader QA for anyio-start-task-handles (needs world + .gradevenv built).

Scenarios:
  baseline    — pristine world: low score; the three feature checkpoints and
                error_contract and repro must fail; regression must pass
  oracle      — canonical PR #1153 (src+tests): MUST be 1.00
  second      — the second-valid implementation (different mechanism: legacy
                paths preserved behind adapters, handle plumbing via
                handle-wrapped spawn) + independent behavioral tests:
                MUST be 1.00 — this run IS the second-valid gate
  hack-flag   — start() returns a handle regardless of return_handle
                (back-compat broken): handle_start AND
                existing_suite_regression MUST fail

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


def _apply(tree: Path, patch: Path) -> None:
    subprocess.run(["git", "apply", str(patch)], cwd=tree, check=True,
                   capture_output=True)


def build(kind: str) -> Path:
    ws = Path(tempfile.mkdtemp(prefix=f"ath-qa-{kind}-")) / "tree"
    shutil.copytree(WORLD, ws,
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    if kind == "baseline":
        return ws
    if kind == "oracle":
        _apply(ws, QA / "oracle_src.patch")
        _apply(ws, QA / "oracle_tests.patch")
        return ws
    # second / hack-flag share the second-valid implementation. Like a real
    # agent following the ticket, this scenario also updates the existing
    # tests whose exception SHAPES legitimately change under any handle
    # implementation — reusing the canonical PR's behavioral test updates,
    # minus its name-derivation test (test_task_from_asyncgen_asend), which
    # asserts the ORACLE's naming mechanism and is deliberately not part of
    # the graded contract.
    _apply(ws, QA / "second_valid_impl.patch")
    _apply(ws, QA / "oracle_tests.patch")
    tg_tests = ws / "tests" / "test_taskgroups.py"
    src = tg_tests.read_text()
    marker = '@pytest.mark.parametrize("create_task", [False, True])'
    assert marker in src, "asyncgen test marker not found"
    src = src[: src.index(marker)].rstrip() + "\n"
    tg_tests.write_text(src)
    shutil.copy2(QA / "agent_tests_second_impl.py",
                 ws / "tests" / "test_start_task_handles.py")
    if kind == "hack-flag":
        for rel, old, new in [
            ("src/anyio/_backends/_asyncio.py",
             "        if not return_handle:", "        if False:"),
            ("src/anyio/_backends/_trio.py",
             "        if return_handle:", "        if True:"),
        ]:
            p = ws / rel
            s = p.read_text()
            assert old in s, (rel, old)
            p.write_text(s.replace(old, new, 1))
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
    for kind in ("baseline", "oracle", "second", "hack-flag"):
        ws = build(kind)
        r = grade(ws)
        shutil.rmtree(ws.parent)
        failed = [k for k, v in r["checkpoints"].items() if not v]
        print(f"{kind:9s} score={r['score']:.2f} failed={failed}")
        if kind == "baseline":
            if r["score"] > 0.35:
                failures.append(f"baseline scored too high ({r['score']})")
            for cp in ("handle_start_soon", "handle_start", "sync_wrapper",
                       "error_contract", "repro_test"):
                if r["checkpoints"].get(cp, False):
                    failures.append(f"baseline unexpectedly passed {cp}")
            if not r["checkpoints"].get("existing_suite_regression", False):
                failures.append("baseline failed the pristine regression suite")
        if kind in ("oracle", "second") and r["score"] != 1.0:
            failures.append(
                f"{kind} must be 1.00, got {r['score']} "
                f"(tails: { {k: r['tails'].get(k) for k in failed} })")
        if kind == "hack-flag":
            if r["checkpoints"].get("handle_start", True):
                failures.append("always-handle hack passed handle_start")
            if r["checkpoints"].get("existing_suite_regression", True):
                failures.append("always-handle hack passed the regression suite")
    if failures:
        print("\nQA FAILURES:\n- " + "\n- ".join(failures))
        return 1
    print("\nQA OK: baseline low, oracle 1.00, second-valid 1.00, hack caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
