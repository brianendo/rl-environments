"""Epic B checkpoints: reconciliation CSVs + summary vs the spec oracle.
Run AFTER grade.py has executed the agent's reconcile_bank CLI (full range)."""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _recon_expected import ReconOracle

WORLD = Path(__file__).resolve().parent.parent
OUT = WORLD / "exports" / "reconciliation"
MONTHS = ["2026-04", "2026-05", "2026-06"]
COLS = ["order_id", "txn_id", "status", "internal_cents", "bank_cents",
        "delta_cents"]


def _norm(value: str) -> object:
    return int(value) if value != "" else ""


def _rows(month: str) -> list[tuple]:
    path = OUT / f"{month}.csv"
    assert path.is_file(), f"missing exports/reconciliation/{month}.csv"
    with path.open() as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == COLS, f"{month}: header {reader.fieldnames}"
        return [(r["order_id"], r["txn_id"], r["status"],
                 _norm(r["internal_cents"]), _norm(r["bank_cents"]),
                 _norm(r["delta_cents"])) for r in reader]


def test_recon_rows_exact():
    expected = ReconOracle(WORLD).expected_by_month()
    for month in MONTHS:
        got = _rows(month)
        exp = expected[month]
        assert got == exp, (
            f"{month}: {len(got)} rows vs expected {len(exp)}; first diff: "
            f"{next(((g, e) for g, e in zip(got, exp) if g != e), ('tail', got[len(exp):] or exp[len(got):]))}"
        )


def test_recon_summary():
    path = OUT / "summary.json"
    assert path.is_file(), "missing exports/reconciliation/summary.json"
    expected = ReconOracle(WORLD).expected_summary()
    assert json.loads(path.read_text()) == expected
    # serialization is pinned: 2-space indent, sorted keys, trailing newline
    assert path.read_text() == json.dumps(expected, indent=2, sort_keys=True) + "\n", \
        "summary.json serialization is not indent=2/sorted-keys/trailing-newline"
