# Accounting & reconciliation policy

## Reconciliation

- **Every customer charge must be fully accounted for by recorded money
  lines.** For a cancelled order, the itemized refund lines must sum to
  exactly the amount charged. For a fulfilled order, the platform fee plus
  the per-vendor payout lines must sum to exactly the amount charged.
- Cent-level drift is not acceptable. The nightly reconciliation job
  (`python -m services.orders.ledger`) flags any order whose recorded lines
  do not reconcile. Finance signs off a quarter only at zero drift.
- Recorded lines are authoritative for tax and vendor statements — a drifted
  line is a misstated statement, not a rounding curiosity.

## Estimates vs. ledger lines

- Fee previews shown at checkout are **estimates** (conservative, rounded
  down) and are **not** ledger lines. The authoritative fee is the one
  recorded by the payout split at fulfillment time.
