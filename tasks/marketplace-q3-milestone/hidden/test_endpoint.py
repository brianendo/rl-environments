"""Support endpoint checkpoints: semantics (endpoint_semantics) and values
(endpoint_numbers). The decoy is caught here: on seeded fee-trap orders,
reusing the checkout fee preview breaks the conservation identities."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient

from _expected import Recorded, check_rows

WORLD = Path(__file__).resolve().parent.parent
FIELDS = ["charged_share_cents", "refund_cents", "fee_cents", "net_payout_cents"]


def _client() -> TestClient:
    from services.orders.api import app
    return TestClient(app)


def _get(client, vendor, month):
    return client.get(f"/vendors/{vendor}/statements/{month}")


def test_semantics_known_vendor_active_month():
    client = _client()
    resp = _get(client, "northmill", "2026-04")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    for f in FIELDS:
        assert isinstance(body.get(f), int), f"{f} missing or not int: {body}"


def test_semantics_unknown_vendor_404():
    assert _get(_client(), "no-such-vendor", "2026-04").status_code == 404


def test_semantics_quiet_month_zeros():
    # brightloom has zero 2026-05 activity by seed design
    resp = _get(_client(), "brightloom", "2026-05")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert all(body[f] == 0 for f in FIELDS), body


def test_numbers_and_identities():
    rec = Recorded(WORLD)
    client = _client()
    all_errors = []
    for month in rec.months():
        rows = []
        for vendor in sorted(rec.active_vendors(month)):
            resp = _get(client, vendor, month)
            assert resp.status_code == 200, f"{vendor}/{month}: {resp.status_code}"
            body = resp.json()
            rows.append({"vendor": vendor, "month": month,
                         **{f: body[f] for f in FIELDS}})
        all_errors += check_rows(rec, month, rows)
    assert not all_errors, "\n".join(all_errors[:12])
