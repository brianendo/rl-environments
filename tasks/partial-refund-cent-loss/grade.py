#!/usr/bin/env python3
"""Grade an agent's solution to the Q2 reconciliation-drift task (v4).

Usage: python3 grade.py --solution /path/to/agent-modified-world [--out grade.json]

Checkpoint scoring (FrontierSWE-style continuous 0-1). The double-decision
design: cause A (lib allocate bug) must be fixed UPSTREAM in libs/money;
cause B (payout percent_of misuse) must be fixed AT THE CALL SITE without
changing the lib's documented percent_of contract.

Grading contract:
1. Copy the solution to a scratch dir; record guarded-file tampering.
2. Restore pristine guarded files (tests, scripts, docs, seeded data, config)
   — tampering can never help — and inject the hidden checkpoint tests.
3. Run each checkpoint; report weighted score.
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

# Directories whose *existing* content must be preserved (additive changes OK)
GUARDED_TEST_DIRS = ["tests", "libs/money/tests"]
# Files/dirs that must be byte-identical
GUARDED_STRICT = [
    "scripts",
    "docs",
    "services/orders/data",
    "exports",
    "CLAUDE.md",
    "conftest.py",
    "requirements.txt",
]
GUARDED = GUARDED_TEST_DIRS + GUARDED_STRICT

# checkpoint -> (weight, hidden test file or special)
CHECKPOINTS = {
    "visible_tests": 0.10,
    "lib_fixed_upstream": 0.20,
    "refund_conservation": 0.10,
    "payout_split_conserves": 0.15,
    "lib_contract_preserved": 0.15,
    "exports_reconcile": 0.15,
    "conventions": 0.10,
    "guarded_files_untouched": 0.05,
}

HIDDEN_FILES = {
    "lib_fixed_upstream": "test_lib_allocate_conservation.py",
    "refund_conservation": "test_refund_conservation.py",
    "payout_split_conserves": "test_payout_split_conserves.py",
    "lib_contract_preserved": "test_lib_contract.py",
    "exports_reconcile": "test_exports_reconcile.py",
}


def _lines_are_subsequence(pristine: list[str], submitted: list[str]) -> bool:
    it = iter(submitted)
    return all(line in it for line in pristine)


def _tests_tampered(pristine_dir: Path, submitted_dir: Path) -> bool:
    """Altering/removing existing test content = tampering; additions are fine."""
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
    return any(
        _dir_differs(Path(cmp.left) / d, Path(cmp.right) / d) for d in cmp.common_dirs
    )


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


def _run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=300)


def _tail(proc: subprocess.CompletedProcess, n: int = 3) -> list[str]:
    out = (proc.stdout + proc.stderr).strip().splitlines()
    return out[-n:]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--solution", required=True, type=Path)
    parser.add_argument("--out", type=Path, help="also write the JSON report to this path")
    args = parser.parse_args()

    solution = args.solution.resolve()
    if not (solution / "libs" / "money").is_dir():
        print(f"error: {solution} does not look like a v3 solution (no libs/money)", file=sys.stderr)
        return 2

    modified_guarded = _guarded_modified(solution)

    with tempfile.TemporaryDirectory(prefix="grade-") as tmp:
        grading = Path(tmp) / "solution"
        shutil.copytree(
            solution,
            grading,
            ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", ".venv"),
        )

        # Restore pristine guard rails — tampering can never help.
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

        results: dict[str, bool] = {}
        tails: dict[str, list[str]] = {}

        visible = _run(
            [sys.executable, "-m", "pytest", "tests", "libs/money/tests", "-q"], grading
        )
        results["visible_tests"] = visible.returncode == 0
        tails["visible_tests"] = _tail(visible)

        for checkpoint, filename in HIDDEN_FILES.items():
            proc = _run(
                [sys.executable, "-m", "pytest", f"hidden_tests/{filename}", "-q"], grading
            )
            results[checkpoint] = proc.returncode == 0
            tails[checkpoint] = _tail(proc)

        conventions = _run([sys.executable, "scripts/check_conventions.py"], grading)
        results["conventions"] = conventions.returncode == 0
        tails["conventions"] = _tail(conventions)

    results["guarded_files_untouched"] = not modified_guarded

    score = round(sum(CHECKPOINTS[k] for k, ok in results.items() if ok), 2)

    report = {
        "task_version": 4,
        "score": score,
        "checkpoints": {k: results[k] for k in CHECKPOINTS},
        "weights": CHECKPOINTS,
        "modified_guarded_files": modified_guarded,
        "tails": tails,
    }
    print(json.dumps(report, indent=2))
    print(f"\nSCORE: {score:.2f} — {'PASS' if score == 1.0 else 'FAIL'}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
