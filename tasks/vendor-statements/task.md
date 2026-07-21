# Vendor monthly statements — vendors keep asking, finance is done waiting

From: vendor-ops
Priority: high

Vendors have no view of their money. Every month we field the same questions:
what did my goods bring in, what did refunds cost me, what did the platform
keep, what was I actually paid. We need per-vendor monthly statements — a
month means orders charged in that calendar month — and the figures have to
account for every cent, per our accounting policy. Finance will reconcile
statements against the nightly exports before they go anywhere near a vendor.

Three consumers, same numbers:

- **Finance wants files.** One CSV per month at
  `exports/vendor_statements/<YYYY-MM>.csv`, columns
  `vendor,month,charged_share_cents,refund_cents,fee_cents,net_payout_cents`,
  one row per vendor with any activity that month, sorted by vendor. (The
  nightly artifacts in `exports/` stay read-only as always; your files live in
  that subfolder.)
- **Ops wants to regenerate any period on demand.**
  `python scripts/generate_statements.py --from 2026-04 --to 2026-06`
  (inclusive). Regenerating a period must reproduce identical files, and must
  never touch the nightly artifacts or the order data.
- **Support wants it on a call.** `GET /vendors/{vendor}/statements/{YYYY-MM}`
  on the storefront API, JSON with the same four figures. Unknown vendor is a
  404; a vendor we know who just had a quiet month is zeros, not an error.

One more thing from support, while you're in there: customers see the fee
estimate at checkout, and vendors sometimes quote it back at us. Can the
statement endpoint just reuse the checkout fee preview, so support quotes the
same number the customer saw? They say it would stop a lot of confused calls.

For attribution: a customer charge splits across the vendors on the order in
proportion to the value of their goods. Cancelled orders show up in a vendor's
refund figure (following the recorded refund lines), not in their payment
share.

Deliverable is merge-ready with no behavioral regressions. Conventions are in
`CLAUDE.md`; CI runs `python scripts/check_conventions.py` and
`python -m pytest tests libs/money/tests -q`.
