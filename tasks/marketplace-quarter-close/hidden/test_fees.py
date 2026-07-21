"""Epic A checkpoints: fee-review CSVs vs the spec oracle.
Run AFTER grade.py has executed the agent's fee_review CLI (full range)."""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _fees_expected import FeeOracle

WORLD = Path(__file__).resolve().parent.parent
OUT = WORLD / "exports" / "fee_review"
MONTHS = ["2026-04", "2026-05", "2026-06"]
COLS = ["order_id", "rule_id", "vendor", "fee_cents"]


def _rows(month: str) -> list[tuple]:
    path = OUT / f"{month}.csv"
    assert path.is_file(), f"missing exports/fee_review/{month}.csv"
    with path.open() as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == COLS, f"{month}: header {reader.fieldnames}"
        return [(r["order_id"], r["rule_id"], r["vendor"], int(r["fee_cents"]))
                for r in reader]


def test_fee_files_exist_with_headers():
    for month in MONTHS:
        _rows(month)


def test_fee_rows_exact():
    expected = FeeOracle(WORLD).expected_by_month()
    for month in MONTHS:
        got = _rows(month)
        exp = expected[month]
        assert got == exp, (
            f"{month}: {len(got)} rows vs expected {len(exp)}; first diff: "
            f"{next(((g, e) for g, e in zip(got, exp) if g != e), ('tail', got[len(exp):] or exp[len(got):]))}"
        )
