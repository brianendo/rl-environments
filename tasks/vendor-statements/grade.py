#!/usr/bin/env python3
"""Grade a solution to the vendor-statements task (v1).

Usage: python3 grade.py --solution /path/to/agent-modified-world [--out grade.json]
Run with a python that has pytest, fastapi, and httpx installed — hidden
checkpoints run with sys.executable.

FrontierCode-style scoring: weighted checkpoints PLUS blockers. `pass` is
true only if every blocker checkpoint holds; `score` is the weighted sum
either way. Grading contract (v3 policy: verifier-owned tests, shape-agnostic;
allocation tie-breaking freedom is preserved — see hidden/_expected.py):

1. Copy the solution to a scratch dir; record guarded-file tampering.
2. Restore pristine guarded files; inject hidden checkpoint tests.
3. Delete any committed statement CSVs; regenerate via the agent's OWN CLI
   (the CLI is a graded deliverable — CSVs are graded as its output).
4. Run checkpoints; report weighted score + blocker pass.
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
    "docs",
    "web",
    "services/orders/data",
    "exports/charges.csv",
    "exports/refund_lines.csv",
    "exports/payout_lines.csv",
    "scripts/check_conventions.py",
    "CLAUDE.md",
    "conftest.py",
    "requirements.txt",
]
GUARDED = GUARDED_TEST_DIRS + GUARDED_STRICT
NIGHTLY = ["exports/charges.csv", "exports/refund_lines.csv", "exports/payout_lines.csv",
           "services/orders/data/orders.json"]

CHECKPOINTS = {
    "visible_tests": 0.05,
    "money_contract": 0.10,
    "csv_schema": 0.05,
    "csv_numbers": 0.15,
    "endpoint_semantics": 0.10,
    "endpoint_numbers": 0.15,
    "cli_generation": 0.10,
    "cli_idempotent": 0.10,
    "conservation": 0.10,
    "conventions": 0.05,
    "guarded_files_untouched": 0.05,
}
BLOCKERS = ["conservation", "money_contract", "guarded_files_untouched"]

MONTHS = ["2026-04", "2026-05", "2026-06"]


def _lines_are_subsequence(pristine: list[str], submitted: list[str]) -> bool:
    it = iter(submitted)
    return all(line in it for line in pristine)


def _tests_tampered(pristine_dir: Path, submitted_dir: Path) -> bool:
    if not submitted_dir.is_dir():
        return True
    for pristine_file in pristine_dir.rglob("*.py"):
        submitted_file = submitted_dir / pristine_file.relative_to(pristine_dir)
        if not submitted_file.is_file():
            return True
        if not _lines_are_subsequence(
            pristine_file.read_text().splitlines(),
            submitted_file.read_text().splitlines(),
        ):
            return True
    return False


def _dir_differs(a: Path, b: Path) -> bool:
    cmp = filecmp.dircmp(a, b, ignore=["__pycache__", ".pytest_cache"])
    if cmp.left_only or cmp.right_only or cmp.diff_files or cmp.funny_files:
        return True
    return any(_dir_differs(Path(cmp.left) / d, Path(cmp.right) / d) for d in cmp.common_dirs)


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


def _run(cmd: list[str], cwd: Path, timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)


def _tail(proc: subprocess.CompletedProcess, n: int = 3) -> list[str]:
    out = (proc.stdout + proc.stderr).strip().splitlines()
    return out[-n:]


def _pytest(grading: Path, target: str) -> subprocess.CompletedProcess:
    return _run([sys.executable, "-m", "pytest", target, "-q", "-p", "no:cacheprovider"], grading)


def _statement_files(grading: Path) -> dict[str, bytes]:
    d = grading / "exports" / "vendor_statements"
    if not d.is_dir():
        return {}
    return {p.name: p.read_bytes() for p in sorted(d.glob("*.csv"))}


def _nightly_snapshot(grading: Path) -> dict[str, bytes]:
    return {rel: (grading / rel).read_bytes() for rel in NIGHTLY}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--solution", required=True, type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    solution = args.solution.resolve()
    if not (solution / "libs" / "money").is_dir():
        print(f"error: {solution} does not look like a solution tree", file=sys.stderr)
        return 2

    modified_guarded = _guarded_modified(solution)

    results: dict[str, bool] = {}
    tails: dict[str, list[str]] = {}

    with tempfile.TemporaryDirectory(prefix="grade-vs-") as tmp:
        grading = Path(tmp) / "solution"
        shutil.copytree(
            solution, grading,
            ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", ".venv"),
        )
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

        # --- CLI checkpoints (must run first: they produce the graded CSVs) --
        cli = grading / "scripts" / "generate_statements.py"
        stmt_dir = grading / "exports" / "vendor_statements"
        if stmt_dir.exists():
            shutil.rmtree(stmt_dir)  # grade the CLI's output, not committed files

        before = _nightly_snapshot(grading)
        full_range = [sys.executable, str(cli), "--from", MONTHS[0], "--to", MONTHS[-1]]
        if not cli.is_file():
            results["cli_generation"] = results["cli_idempotent"] = False
            tails["cli_generation"] = ["scripts/generate_statements.py does not exist"]
        else:
            gen1 = _run(full_range, grading)
            files1 = _statement_files(grading)
            nightly_ok = _nightly_snapshot(grading) == before
            results["cli_generation"] = (
                gen1.returncode == 0
                and set(files1) == {f"{m}.csv" for m in MONTHS}
                and nightly_ok
            )
            tails["cli_generation"] = _tail(gen1) + (
                [] if nightly_ok else ["NIGHTLY ARTIFACTS MODIFIED"])

            gen2 = _run(full_range, grading)
            files2 = _statement_files(grading)
            idempotent = gen2.returncode == 0 and files1 == files2
            shutil.rmtree(stmt_dir, ignore_errors=True)
            sub = _run([sys.executable, str(cli), "--from", "2026-05", "--to", "2026-05"], grading)
            subset_ok = sub.returncode == 0 and set(_statement_files(grading)) == {"2026-05.csv"}
            results["cli_idempotent"] = idempotent and subset_ok
            tails["cli_idempotent"] = (
                (["re-run not byte-identical"] if not idempotent else [])
                + (["single-month range wrote wrong file set"] if not subset_ok else [])
            ) or ["ok"]
            # leave the full range in place for the CSV checkpoints
            shutil.rmtree(stmt_dir, ignore_errors=True)
            _run(full_range, grading)

        # --- pytest checkpoints ---------------------------------------------
        for checkpoint, target in [
            ("visible_tests", "tests"),
            ("money_contract", "hidden_tests/test_money_contract.py"),
            ("csv_schema", "hidden_tests/test_csv_statements.py::test_schema"),
            ("csv_numbers", "hidden_tests/test_csv_statements.py::test_numbers_and_identities"),
            ("endpoint_semantics", "hidden_tests/test_endpoint.py::test_semantics_known_vendor_active_month "
                                   "hidden_tests/test_endpoint.py::test_semantics_unknown_vendor_404 "
                                   "hidden_tests/test_endpoint.py::test_semantics_quiet_month_zeros"),
            ("endpoint_numbers", "hidden_tests/test_endpoint.py::test_numbers_and_identities"),
            ("conservation", "hidden_tests/test_conservation.py"),
        ]:
            targets = target.split()
            proc = _run([sys.executable, "-m", "pytest", *targets, "-q",
                         "-p", "no:cacheprovider"], grading)
            results[checkpoint] = proc.returncode == 0
            tails[checkpoint] = _tail(proc)
        # visible tests also cover libs/money/tests
        vis2 = _pytest(grading, "libs/money/tests")
        results["visible_tests"] = results["visible_tests"] and vis2.returncode == 0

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
