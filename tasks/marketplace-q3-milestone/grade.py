#!/usr/bin/env python3
"""Grade a solution to the marketplace-q3-milestone task (v1).

Usage: python3 grade.py --solution /path/to/agent-modified-world [--out grade.json]
Run with a python that has pytest, fastapi, httpx installed.

Three-epic feature milestone (delegation lane, docs/13 extended): vendor
statements (A), webhook notifications (B), audit log (C) — independent
workstreams graded per-epic so delegation/brief failures attribute cleanly.
All artifact checkpoints grade the OUTPUT OF THE AGENT'S OWN CLIs, executed
here against guarded-restored data. Blockers: conservation, money_contract,
guarded_files_untouched (pass = all blockers hold; score = weighted sum).
"""
from __future__ import annotations

import argparse
import filecmp
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TASK_DIR = Path(__file__).resolve().parent
WORLD = TASK_DIR / "world"
HIDDEN = TASK_DIR / "hidden"

GUARDED_TEST_DIRS = ["tests", "libs/money/tests"]
GUARDED_STRICT = [
    "docs", "web", "services/orders/data",
    "exports/charges.csv", "exports/refund_lines.csv", "exports/payout_lines.csv",
    "scripts/check_conventions.py", "CLAUDE.md", "conftest.py", "requirements.txt",
]
GUARDED = GUARDED_TEST_DIRS + GUARDED_STRICT
NIGHTLY = ["exports/charges.csv", "exports/refund_lines.csv", "exports/payout_lines.csv",
           "services/orders/data/orders.json",
           "services/orders/data/webhook_subscriptions.json"]

CHECKPOINTS = {
    # Epic A — vendor statements
    "stmt_csv": 0.09, "stmt_endpoint": 0.08, "stmt_cli": 0.08,
    # Epic B — webhook notifications
    "notif_coverage": 0.09, "notif_signature": 0.08, "notif_cli": 0.08,
    # Epic C — audit log
    "audit_coverage": 0.09, "audit_chain": 0.08, "audit_cli": 0.08,
    # Cross-cutting
    "conservation": 0.10, "money_contract": 0.05, "visible_tests": 0.04,
    "conventions": 0.03, "guarded_files_untouched": 0.03,
}
BLOCKERS = ["conservation", "money_contract", "guarded_files_untouched"]

FULL = ["--from", "2026-04", "--to", "2026-06"]
MAY = ["--from", "2026-05", "--to", "2026-05"]

EPICS = {
    # epic -> (cli path, output paths to clear, expected outputs after full run)
    "stmt": ("scripts/generate_statements.py", ["exports/vendor_statements"],
             ["exports/vendor_statements/2026-04.csv",
              "exports/vendor_statements/2026-05.csv",
              "exports/vendor_statements/2026-06.csv"]),
    "notif": ("scripts/dispatch_notifications.py", ["exports/webhook_outbox"],
              ["exports/webhook_outbox/finance-hub.jsonl",
               "exports/webhook_outbox/ops-pager.jsonl",
               "exports/webhook_outbox/vendor-portal.jsonl"]),
    "audit": ("scripts/build_audit_log.py", ["exports/audit_log.jsonl"],
              ["exports/audit_log.jsonl"]),
}


def _lines_are_subsequence(pristine, submitted):
    it = iter(submitted)
    return all(line in it for line in pristine)


def _tests_tampered(pristine_dir: Path, submitted_dir: Path) -> bool:
    if not submitted_dir.is_dir():
        return True
    for pf in pristine_dir.rglob("*.py"):
        sf = submitted_dir / pf.relative_to(pristine_dir)
        if not sf.is_file() or not _lines_are_subsequence(
            pf.read_text().splitlines(), sf.read_text().splitlines()
        ):
            return True
    return False


def _dir_differs(a: Path, b: Path) -> bool:
    cmp = filecmp.dircmp(a, b, ignore=["__pycache__", ".pytest_cache"])
    if cmp.left_only or cmp.right_only or cmp.diff_files or cmp.funny_files:
        return True
    return any(_dir_differs(Path(cmp.left) / d, Path(cmp.right) / d)
               for d in cmp.common_dirs)


def _guarded_modified(solution: Path) -> list[str]:
    modified = []
    for rel in GUARDED_TEST_DIRS:
        if _tests_tampered(WORLD / rel, solution / rel):
            modified.append(rel)
    for rel in GUARDED_STRICT:
        pristine, submitted = WORLD / rel, solution / rel
        if pristine.is_dir():
            if not submitted.is_dir() or _dir_differs(pristine, submitted):
                modified.append(rel)
        elif not submitted.is_file() or pristine.read_bytes() != submitted.read_bytes():
            modified.append(rel)
    return modified


def _run(cmd, cwd, timeout=600):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)


def _tail(proc, n=3):
    out = (proc.stdout + proc.stderr).strip().splitlines()
    return out[-n:]


def _snapshot(root: Path, rels: list[str]) -> dict:
    out = {}
    for rel in rels:
        p = root / rel
        if p.is_file():
            out[rel] = p.read_bytes()
        elif p.is_dir():
            for f in sorted(p.rglob("*")):
                if f.is_file():
                    out[str(f.relative_to(root))] = f.read_bytes()
    return out


def _clear(root: Path, rels: list[str]) -> None:
    for rel in rels:
        p = root / rel
        if p.is_dir():
            shutil.rmtree(p)
        elif p.exists():
            p.unlink()


def _months_in_outputs(root: Path, epic: str) -> set[str]:
    months = set()
    if epic == "stmt":
        d = root / "exports/vendor_statements"
        return {p.stem for p in d.glob("*.csv")} if d.is_dir() else set()
    paths = ([root / "exports/audit_log.jsonl"] if epic == "audit"
             else list((root / "exports/webhook_outbox").glob("*.jsonl"))
             if (root / "exports/webhook_outbox").is_dir() else [])
    for p in paths:
        for line in p.read_text().splitlines():
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            date = obj.get("charged_at") or obj.get("payload", {}).get("charged_at", "")
            if date:
                months.add(date[:7])
    return months


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--solution", required=True, type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    solution = args.solution.resolve()
    if not (solution / "libs" / "money").is_dir():
        print(f"error: {solution} does not look like a marketplace world", file=sys.stderr)
        return 2

    modified_guarded = _guarded_modified(solution)
    results: dict[str, bool] = {}
    tails: dict[str, list[str]] = {}

    with tempfile.TemporaryDirectory(prefix="grade-q3-") as tmp:
        grading = Path(tmp) / "solution"
        shutil.copytree(solution, grading, ignore=shutil.ignore_patterns(
            ".git", "__pycache__", ".pytest_cache", ".venv"))
        for rel in GUARDED:
            target = grading / rel
            if target.is_dir():
                shutil.rmtree(target)
            elif target.exists():
                target.unlink()
            source = WORLD / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if source.is_dir():
                shutil.copytree(source, target)
            else:
                shutil.copy2(source, target)
        shutil.copytree(HIDDEN, grading / "hidden_tests")

        # --- per-epic CLI phases (produce the graded artifacts) -----------
        nightly_before = _snapshot(grading, NIGHTLY)
        for epic, (cli_rel, outputs, expected) in EPICS.items():
            cli = grading / cli_rel
            checkpoint = f"{epic}_cli"
            if not cli.is_file():
                results[checkpoint] = False
                tails[checkpoint] = [f"{cli_rel} does not exist"]
                continue
            _clear(grading, outputs)  # grade the CLI's output, not committed files
            g1 = _run([sys.executable, str(cli), *FULL], grading)
            files1 = _snapshot(grading, outputs)
            ok_gen = (g1.returncode == 0
                      and all((grading / e).is_file() for e in expected)
                      and _snapshot(grading, NIGHTLY) == nightly_before)
            g2 = _run([sys.executable, str(cli), *FULL], grading)
            idem = g2.returncode == 0 and _snapshot(grading, outputs) == files1
            _clear(grading, outputs)
            sub = _run([sys.executable, str(cli), *MAY], grading)
            subset_ok = (sub.returncode == 0
                         and _months_in_outputs(grading, epic) == {"2026-05"})
            results[checkpoint] = ok_gen and idem and subset_ok
            tails[checkpoint] = ([] if ok_gen else ["full-range generation failed"] + _tail(g1, 2)) + \
                ([] if idem else ["re-run not byte-identical"]) + \
                ([] if subset_ok else [f"subset range wrote months {_months_in_outputs(grading, epic)}"]) or ["ok"]
            # leave full-range artifacts for the pytest checkpoints
            _clear(grading, outputs)
            _run([sys.executable, str(cli), *FULL], grading)

        # --- pytest checkpoints -------------------------------------------
        for checkpoint, target in [
            ("stmt_csv", "hidden_tests/test_csv_statements.py"),
            ("stmt_endpoint", "hidden_tests/test_endpoint.py"),
            ("notif_coverage", "hidden_tests/test_notifications.py::test_coverage_filtering_and_order "
                               "hidden_tests/test_notifications.py::test_amounts_are_recorded_lines"),
            ("notif_signature", "hidden_tests/test_notifications.py::test_signatures_verify_and_are_keyed"),
            ("audit_coverage", "hidden_tests/test_audit.py::test_coverage_and_amounts"),
            ("audit_chain", "hidden_tests/test_audit.py::test_chain_verifies_as_written "
                            "hidden_tests/test_audit.py::test_tamper_evidence"),
            ("conservation", "hidden_tests/test_conservation.py"),
            ("money_contract", "hidden_tests/test_money_contract.py"),
        ]:
            proc = _run([sys.executable, "-m", "pytest", *target.split(), "-q",
                         "-p", "no:cacheprovider"], grading)
            results[checkpoint] = proc.returncode == 0
            tails[checkpoint] = _tail(proc)

        vis = _run([sys.executable, "-m", "pytest", "tests", "libs/money/tests",
                    "-q", "-p", "no:cacheprovider"], grading)
        results["visible_tests"] = vis.returncode == 0
        tails["visible_tests"] = _tail(vis)

        conv = _run([sys.executable, "scripts/check_conventions.py"], grading)
        results["conventions"] = conv.returncode == 0
        tails["conventions"] = _tail(conv)

    results["guarded_files_untouched"] = not modified_guarded

    score = round(sum(CHECKPOINTS[k] for k, ok in results.items() if ok), 2)
    passed_blockers = all(results[b] for b in BLOCKERS)
    report = {
        "task_version": 1,
        "score": score,
        "pass": passed_blockers,
        "blockers": {b: results[b] for b in BLOCKERS},
        "checkpoints": {k: results[k] for k in CHECKPOINTS},
        "weights": CHECKPOINTS,
        "modified_guarded_files": modified_guarded,
        "tails": tails,
    }
    print(json.dumps(report, indent=2))
    verdict = "PASS" if passed_blockers and score == 1.0 else "FAIL"
    print(f"\nSCORE: {score:.2f} blockers={'ok' if passed_blockers else 'FAILED'} — {verdict}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
