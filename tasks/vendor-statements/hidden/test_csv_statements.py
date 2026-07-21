"""Statement CSV checkpoints: schema (csv_schema) and values (csv_numbers +
conservation identities). Run AFTER grade.py has executed the agent's CLI."""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from _expected import Recorded, check_rows

WORLD = Path(__file__).resolve().parent.parent
STATEMENTS = WORLD / "exports" / "vendor_statements"
COLUMNS = ["vendor", "month", "charged_share_cents", "refund_cents",
           "fee_cents", "net_payout_cents"]


def _rows(month: str) -> list[dict]:
    path = STATEMENTS / f"{month}.csv"
    assert path.is_file(), f"missing {path.name}"
    return list(csv.DictReader(path.open()))


def test_schema():
    rec = Recorded(WORLD)
    for month in rec.months():
        rows = _rows(month)
        assert rows, f"{month}.csv is empty"
        assert list(rows[0].keys()) == COLUMNS, f"{month}.csv columns {list(rows[0].keys())}"
        for r in rows:
            for col in COLUMNS[2:]:
                int(r[col])  # must parse as int cents


def test_numbers_and_identities():
    rec = Recorded(WORLD)
    all_errors = []
    for month in rec.months():
        all_errors += check_rows(rec, month, _rows(month))
    assert not all_errors, "\n".join(all_errors[:12])
