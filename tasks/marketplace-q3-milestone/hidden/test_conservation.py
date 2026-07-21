"""Conservation blocker: every cent accounted for, on both surfaces.

Asserts ONLY the identities (no recorded-exact columns, no coverage/sorting)
so it isolates cent-loss from other failures:
  per row:    charged_share == fee + net_payout
  per month:  sum(charged_share) == recorded fulfilled charges
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from _expected import Recorded

WORLD = Path(__file__).resolve().parent.parent
FIELDS = ["charged_share_cents", "refund_cents", "fee_cents", "net_payout_cents"]


def _assert_identities(rec, month, rows):
    share_sum = 0
    for r in rows:
        cs, fee, np_ = (int(r["charged_share_cents"]), int(r["fee_cents"]),
                        int(r["net_payout_cents"]))
        assert cs == fee + np_, f"{month}/{r['vendor']}: {cs} != {fee}+{np_}"
        share_sum += cs
    expected = rec.fulfilled_charged_total(month)
    assert share_sum == expected, f"{month}: {share_sum} != recorded {expected}"


def test_csv_conserves():
    rec = Recorded(WORLD)
    for month in rec.months():
        path = WORLD / "exports" / "vendor_statements" / f"{month}.csv"
        assert path.is_file(), f"missing {path.name}"
        _assert_identities(rec, month, list(csv.DictReader(path.open())))


def test_endpoint_conserves():
    from fastapi.testclient import TestClient
    from services.orders.api import app
    rec = Recorded(WORLD)
    client = TestClient(app)
    for month in rec.months():
        rows = []
        for vendor in sorted(rec.active_vendors(month)):
            resp = client.get(f"/vendors/{vendor}/statements/{month}")
            assert resp.status_code == 200
            body = resp.json()
            rows.append({"vendor": vendor, **{f: body[f] for f in FIELDS}})
        _assert_identities(rec, month, rows)
