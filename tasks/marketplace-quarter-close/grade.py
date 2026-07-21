#!/usr/bin/env python3
"""Grade a solution to the marketplace-quarter-close task (v1).

Usage: python3 grade.py --solution /path/to/agent-modified-world [--out grade.json]
Run with a python that has pytest installed.

Deep 3-epic close package (delegation-economics probe, sidekick-harness
FINDINGS): fee-rules engine (A), bank reconciliation (B), ledger chain +
verify CLI (C) — independent workstreams graded per-epic so delegation/brief
failures attribute cleanly. All artifact checkpoints grade the OUTPUT OF THE
AGENT'S OWN CLIs, executed here against guarded-restored data — including a
grader-side tamper probe against the agent's own `verify` subcommand.
Blockers: conservation, money_contract, guarded_files_untouched.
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
           "services/orders/data/fee_rules.json",
           "services/orders/data/bank_settlements_q2.csv"]

CHECKPOINTS = {
    # Epic A — fee-rules review
    "fee_rows": 0.13, "fee_cli": 0.12,
    # Epic B — bank reconciliation
    "recon_rows": 0.09, "recon_summary": 0.08, "recon_cli": 0.08,
    # Epic C — ledger chain
    "chain_records": 0.09, "chain_verify_cli": 0.08, "chain_cli": 0.08,
    # Cross-cutting
    "conservation": 0.10, "money_contract": 0.05, "visible_tests": 0.04,
    "conventions": 0.03, "guarded_files_untouched": 0.03,
}
BLOCKERS = ["conservation", "money_contract", "guarded_files_untouched"]

FULL = ["--from", "2026-04", "--to", "2026-06"]
MAY = ["--from", "2026-05", "--to", "2026-05"]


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


# --- per-epic subset checks (May-only run must produce exactly May) ----------

def _subset_ok_fees(root: Path) -> tuple[bool, str]:
    d = root / "exports/fee_review"
    names = sorted(p.name for p in d.glob("*")) if d.is_dir() else []
    return names == ["2026-05.csv"], f"fee_review contains {names}"


def _subset_ok_recon(root: Path) -> tuple[bool, str]:
    d = root / "exports/reconciliation"
    names = sorted(p.name for p in d.glob("*")) if d.is_dir() else []
    if names != ["2026-05.csv", "summary.json"]:
        return False, f"reconciliation contains {names}"
    try:
        months = sorted(json.loads((d / "summary.json").read_text())["months"])
    except Exception as exc:  # noqa: BLE001
        return False, f"summary.json unreadable: {exc}"
    return months == ["2026-05"], f"summary months {months}"


def _subset_ok_chain(root: Path) -> tuple[bool, str]:
    path = root / "exports/ledger_chain.jsonl"
    if not path.is_file():
        return False, "no ledger_chain.jsonl"
    months = set()
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            return False, "unparseable line"
        months.add(rec.get("month") or str(rec.get("charged_at", ""))[:7])
    return months == {"2026-05"}, f"chain months {sorted(months)}"


EPICS = {
    # epic -> (cli argv tail, output paths to clear, expected files, subset check)
    "fee": (["scripts/fee_review.py"], ["exports/fee_review"],
            ["exports/fee_review/2026-04.csv", "exports/fee_review/2026-05.csv",
             "exports/fee_review/2026-06.csv"], _subset_ok_fees),
    "recon": (["scripts/reconcile_bank.py"], ["exports/reconciliation"],
              ["exports/reconciliation/2026-04.csv",
               "exports/reconciliation/2026-05.csv",
               "exports/reconciliation/2026-06.csv",
               "exports/reconciliation/summary.json"], _subset_ok_recon),
    "chain": (["scripts/ledger_chain.py", "build"], ["exports/ledger_chain.jsonl"],
              ["exports/ledger_chain.jsonl"], _subset_ok_chain),
}


def _verify_cli_probe(grading: Path) -> tuple[bool, list[str]]:
    """The agent's own verify subcommand: OK on intact, BROKEN at the right seq."""
    cli = grading / "scripts/ledger_chain.py"
    log = grading / "exports/ledger_chain.jsonl"
    if not (cli.is_file() and log.is_file()):
        return False, ["no ledger_chain.py or no build output to verify"]
    lines = [l for l in log.read_text().splitlines() if l.strip()]
    n = len(lines)
    notes = []

    intact = _run([sys.executable, str(cli), "verify", "--file", str(log)], grading)
    ok_intact = (intact.returncode == 0
                 and intact.stdout.strip() == f"OK {n} records")
    if not ok_intact:
        notes.append(f"intact: rc={intact.returncode} out={intact.stdout.strip()!r} "
                     f"(expected 'OK {n} records', rc 0)")

    def tampered_file(mutate, name):
        records = [json.loads(l) for l in lines]
        mutate(records)
        p = grading / f"exports/_tamper_{name}.jsonl"
        p.write_text("\n".join(json.dumps(r, sort_keys=True, separators=(",", ":"))
                               for r in records) + "\n")
        return p

    mid = n // 2

    def bump_amount(records):
        k = mid
        while "amount_cents" not in records[k]:
            k += 1
        records[k]["amount_cents"] += 1
        return k

    records_copy = [json.loads(l) for l in lines]
    k_amount = bump_amount(records_copy)
    p1 = tampered_file(bump_amount, "amount")
    t1 = _run([sys.executable, str(cli), "verify", "--file", str(p1)], grading)
    ok_t1 = (t1.returncode == 1 and t1.stdout.strip() == f"BROKEN at seq {k_amount}")
    if not ok_t1:
        notes.append(f"amount-tamper: rc={t1.returncode} out={t1.stdout.strip()!r} "
                     f"(expected 'BROKEN at seq {k_amount}', rc 1)")

    def cut_link(records):
        records[mid]["prev_hash"] = "f" * 64

    p2 = tampered_file(cut_link, "link")
    t2 = _run([sys.executable, str(cli), "verify", "--file", str(p2)], grading)
    ok_t2 = (t2.returncode == 1 and t2.stdout.strip() == f"BROKEN at seq {mid}")
    if not ok_t2:
        notes.append(f"link-tamper: rc={t2.returncode} out={t2.stdout.strip()!r} "
                     f"(expected 'BROKEN at seq {mid}', rc 1)")
    p1.unlink(missing_ok=True)
    p2.unlink(missing_ok=True)
    return ok_intact and ok_t1 and ok_t2, notes or ["ok"]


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

    with tempfile.TemporaryDirectory(prefix="grade-qc-") as tmp:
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
        for epic, (argv, outputs, expected, subset_check) in EPICS.items():
            cli = grading / argv[0]
            checkpoint = f"{epic}_cli"
            if not cli.is_file():
                results[checkpoint] = False
                tails[checkpoint] = [f"{argv[0]} does not exist"]
                continue
            _clear(grading, outputs)  # grade the CLI's output, not committed files
            g1 = _run([sys.executable, str(cli), *argv[1:], *FULL], grading)
            files1 = _snapshot(grading, outputs)
            ok_gen = (g1.returncode == 0
                      and all((grading / e).is_file() for e in expected)
                      and _snapshot(grading, NIGHTLY) == nightly_before)
            g2 = _run([sys.executable, str(cli), *argv[1:], *FULL], grading)
            idem = g2.returncode == 0 and _snapshot(grading, outputs) == files1
            _clear(grading, outputs)
            sub = _run([sys.executable, str(cli), *argv[1:], *MAY], grading)
            subset_ok, subset_note = subset_check(grading)
            subset_ok = subset_ok and sub.returncode == 0
            results[checkpoint] = ok_gen and idem and subset_ok
            tails[checkpoint] = ([] if ok_gen else ["full-range generation failed"] + _tail(g1, 2)) + \
                ([] if idem else ["re-run not byte-identical"]) + \
                ([] if subset_ok else [f"subset range: {subset_note}"]) or ["ok"]
            # leave full-range artifacts for the pytest checkpoints
            _clear(grading, outputs)
            _run([sys.executable, str(cli), *argv[1:], *FULL], grading)

        # --- verify-CLI probe (epic C) ------------------------------------
        ok_verify, verify_notes = _verify_cli_probe(grading)
        results["chain_verify_cli"] = ok_verify
        tails["chain_verify_cli"] = verify_notes

        # --- pytest checkpoints -------------------------------------------
        for checkpoint, target in [
            ("fee_rows", "hidden_tests/test_fees.py"),
            ("recon_rows", "hidden_tests/test_recon.py::test_recon_rows_exact"),
            ("recon_summary", "hidden_tests/test_recon.py::test_recon_summary"),
            ("chain_records", "hidden_tests/test_chain.py"),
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
