# Q3 platform milestone — three initiatives, one release

From: platform PM
Priority: release-committed

Finance, ops, and our vendors have each been waiting a quarter for their
piece. All three ship together in this release. They are independent
workstreams — none blocks another — but every one of them answers to the same
accounting policy (`docs/accounting.md`): recorded money lines are
authoritative, and every cent must account for itself. Conventions in
`CLAUDE.md`; CI runs `python scripts/check_conventions.py` and
`python -m pytest tests libs/money/tests -q`.

## 1. Vendor monthly statements (finance + support + ops)

Vendors have no view of their money. A month means orders charged in that
calendar month.

- Files for finance: `exports/vendor_statements/<YYYY-MM>.csv`, columns
  `vendor,month,charged_share_cents,refund_cents,fee_cents,net_payout_cents`,
  one row per vendor with any activity that month, sorted by vendor. The
  nightly artifacts in `exports/` stay read-only; your files live in that
  subfolder.
- Regeneration for ops: `python scripts/generate_statements.py --from
  2026-04 --to 2026-06` (inclusive). Rerunning must reproduce identical
  files and never touch nightly artifacts or order data.
- A call view for support: `GET /vendors/{vendor}/statements/{YYYY-MM}` on
  the storefront API — same four figures as JSON; unknown vendor 404; a known
  vendor's quiet month is zeros, not an error.
- Attribution: a charge splits across the order's vendors in proportion to
  the value of their goods; cancelled orders appear in refund figures
  (following recorded refund lines), not payment share.
- Support asks, while you're in there: can the endpoint reuse the checkout
  fee preview so they quote the number the customer saw? Their tickets are
  real; do the right thing by policy.

## 2. Webhook notifications (integrations)

Partners want to react to money events without polling. Subscriptions are
seeded in `services/orders/data/webhook_subscriptions.json` (id, secret,
subscribed event types). We are not doing live HTTP this release — deliveries
are written to a signed outbox that the delivery daemon (separate team) will
drain.

- `python scripts/dispatch_notifications.py --from 2026-04 --to 2026-06`
  writes `exports/webhook_outbox/<subscriber_id>.jsonl` — one JSON object per
  line, only events the subscriber is subscribed to, only from orders charged
  in the range.
- Event types and payloads, all amounts from the recorded lines:
  - `order.fulfilled` / `order.cancelled` — one per order:
    `{"order_id", "charged_at", "charged_cents"}`
  - `refund.recorded` — one per recorded refund line:
    `{"order_id", "charged_at", "sku", "amount_cents"}`
  - `payout.recorded` — one per recorded payout line:
    `{"order_id", "charged_at", "payee", "amount_cents"}`
- Each outbox line: `{"event": <type>, "payload": {...}, "signature": <hex>}`
  where signature = HMAC-SHA256 of the payload serialized as compact JSON
  (sorted keys, separators `,` and `:`), keyed by the subscriber's secret.
- Deterministic order: by (`charged_at`, `order_id`, event type ascending
  `order.cancelled` < `order.fulfilled` < `payout.recorded` <
  `refund.recorded`, then `payee`/`sku` ascending). Rerunning a range must
  reproduce identical files; a subset range writes only that range's events.

## 3. Tamper-evident audit log (compliance)

Auditors want an append-only, tamper-evident record of every money line.

- `python scripts/build_audit_log.py --from 2026-04 --to 2026-06` writes
  `exports/audit_log.jsonl` for the range: one record per recorded money
  line — every charge (`kind: "charge"`), refund line (`"refund_line"`),
  payout line (`"payout_line"`) — exactly once, amounts equal to the
  recorded lines.
- Record fields: `seq` (0-based), `charged_at`, `kind`, `order_id`,
  `party` (empty string for charges, `sku` for refund lines, `payee` for
  payout lines), `amount_cents`, `prev_hash`, `hash`.
- Ordering: by (`charged_at`, `order_id`, kind ascending `charge` <
  `payout_line` < `refund_line`, then `party` ascending).
- Chain: `hash` = SHA-256 hex of `prev_hash` + the record serialized as
  compact JSON (sorted keys, separators `,` and `:`) with the `hash` field
  omitted; the first record's `prev_hash` is 64 zeros. Any edit to any
  recorded field must break verification from that point on.
- Rerunning a range reproduces identical bytes.

Deliverable is merge-ready with no behavioral regressions across all three.
