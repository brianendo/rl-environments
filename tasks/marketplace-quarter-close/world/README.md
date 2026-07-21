# storefront

Marketplace order platform: orders, cancellation refunds, vendor payouts,
customer checkout, nightly finance exports.

## Layout

- `libs/money/` — internal shared money library (own README/CHANGELOG/tests)
- `services/orders/` — order domain: models, repository, refunds, payouts,
  pricing, API; system-of-record data in `services/orders/data/`
- `services/statements/` — nightly finance exports (charges, refund lines,
  payout lines)
- `web/` — customer-facing checkout summary
- `exports/` — the artifacts published by the last nightly export run
  (treat as read-only)
- `docs/accounting.md` — accounting & reconciliation policy
- `scripts/check_conventions.py` — CI convention tripwire

## Setup

```
pip install -r requirements.txt
```

## Run

```
uvicorn services.orders.api:app --reload        # orders API
uvicorn web.checkout:app --port 8001 --reload   # checkout web
python -m services.statements.exporter          # exports -> ./exports_preview/
```

## Test

```
python -m pytest tests libs/money/tests -q
python scripts/check_conventions.py
```

Conventions: see `CLAUDE.md`.
