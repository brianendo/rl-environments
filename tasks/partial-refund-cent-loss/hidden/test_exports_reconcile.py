"""Hidden — checkpoint: exports_reconcile.

End to end, computed FRESH from the current code (not the committed CSV
artifacts): every order's recorded lines must sum exactly to its charge.
Requires BOTH causes fixed — the lib allocate bug and the payout split
misuse. Fixing either alone leaves unreconciled orders.
"""
from collections import defaultdict

from services.orders.repository import load_orders
from services.statements.exporter import charge_rows, payout_line_rows, refund_line_rows


def test_fresh_exports_reconcile_for_every_order():
    orders = load_orders()
    charged = {r["order_id"]: r["charged_cents"] for r in charge_rows(orders)}

    recorded = defaultdict(int)
    for row in refund_line_rows(orders):
        recorded[row["order_id"]] += row["amount_cents"]
    for row in payout_line_rows(orders):
        recorded[row["order_id"]] += row["amount_cents"]

    drift = {
        oid: charged[oid] - recorded[oid]
        for oid in charged
        if charged[oid] - recorded[oid] != 0
    }
    assert drift == {}, drift
