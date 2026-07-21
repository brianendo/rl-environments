# Q2 close package — three deliverables for the quarter close

From: platform PM
Priority: close-committed (finance signs off on the quarter with these)

Finance and compliance are closing Q2 (April–June 2026). Three deliverables,
three different owners waiting: a fee-rules review for the pricing team, a
bank reconciliation for the controllers, and a tamper-evident ledger for the
auditors. They are independent workstreams — none blocks or feeds another —
but all three answer to the same accounting policy (`docs/accounting.md`):
**recorded money lines are authoritative** (the nightly exports
`exports/charges.csv`, `exports/refund_lines.csv`, `exports/payout_lines.csv`
— never recompute an amount that has been recorded), and every cent must
account for itself. Conventions in `CLAUDE.md`; CI runs
`python scripts/check_conventions.py` and
`python -m pytest tests libs/money/tests -q`.

Everything you produce must be deterministic: rerunning any command must
reproduce byte-identical files, and no command may ever modify the nightly
artifacts in `exports/` or anything under `services/orders/data/`.

## 1. Fee-rules review (pricing team)

Pricing wants to see what the proposed Q3 fee schedule *would have charged*
on Q2's actual orders. The proposed rules are in
`services/orders/data/fee_rules.json` (treat as read-only input). This is a
what-if review — it records nothing and changes no money lines.

`python scripts/fee_review.py --from 2026-04 --to 2026-06` (inclusive
months) writes `exports/fee_review/<YYYY-MM>.csv` — one file per month in
the range, always with a header even if the month has no rows. Columns
`order_id,rule_id,vendor,fee_cents`, rows sorted by (`order_id`, `vendor`).

Semantics, exactly:

- Only **fulfilled** orders enter the review (a cancelled order's money
  story is its refunds, not fees). An order belongs to the month of its
  `charged_at`.
- A rule **applies** to an order when ALL of its scope conditions hold
  (a missing scope key is a wildcard):
  - `effective_from` ≤ `charged_at` ≤ `effective_to` (dates, inclusive);
  - `vendors`: the order contains at least one item from a listed vendor;
  - `sku_prefixes`: the order contains at least one item whose sku starts
    with any listed prefix;
  - `min_order_cents`: the order's **recorded charge** is ≥ the threshold.
- Per order, exactly one rule wins: highest `priority`; ties broken by
  lexicographically smallest `id`. Orders with no applicable rule produce
  no rows.
- The fee, by the winning rule's `mode`:
  - `per_order`: base = the order's recorded `charged_cents`. Fee =
    the basis-point fraction of the base **rounded down** (`percent_bps`),
    plus `fixed_cents`, then clamped into [`min_fee_cents`,
    `max_fee_cents`] (either bound may be absent). The clamped fee is then
    split across the order's vendors proportionally to each vendor's goods
    value (sum of `price_cents × qty` of that vendor's items), weights
    given **in order of first appearance of the vendor in the order's
    items** — policy splits go through `Money.allocate`, and one row per
    vendor with a nonzero share.
  - `per_vendor`: first attribute the recorded charge to vendors (same
    goods-value proportional split, same first-appearance order — this is
    the standard attribution from the accounting policy). Then, for each
    vendor **individually in scope** (listed in the rule's `vendors`, or
    every vendor of the order if the rule has no `vendors` key): fee for
    that vendor = basis-point fraction of the vendor's attributed share
    rounded down, plus `fixed_cents`, clamped into
    [`min_fee_cents`, `max_fee_cents`]. One row per in-scope vendor with a
    nonzero clamped fee.
- Never recompute an order's charge from its items — the discount means
  the recorded charge is not the sum of goods. Recorded lines are
  authoritative.

## 2. Bank reconciliation (controllers)

Our settlement provider (Paystream) sent the quarter's bank file:
`services/orders/data/bank_settlements_q2.csv` (read-only input), columns
`txn_id,settled_on,bank_ref,amount` — `amount` is dollars with exactly two
decimals (parse it without ever putting money in a float), and `bank_ref`
is `PAYSTREAM-<digits>` where the digits are the order id's digits
(`ORD-4011` → `PAYSTREAM-4011`).

`python scripts/reconcile_bank.py --from 2026-04 --to 2026-06` writes one
`exports/reconciliation/<YYYY-MM>.csv` per month in the range (header
always) plus `exports/reconciliation/summary.json`.

For every **recorded charge** whose `charged_at` falls in the range
(fulfilled and cancelled both — the charge happened either way):

- Its candidate transactions are the bank rows whose `bank_ref` maps to
  the order id. The settlement window is `charged_at` through
  `charged_at + 3 days` (inclusive).
- If there are no candidates, the charge is `missing_bank`.
- Otherwise exactly one candidate is **the settlement** for the charge —
  the best by this preference order: amount matches AND settles in the
  window; then amount matches; then in the window; then earliest
  `settled_on`; then smallest `txn_id`. Its status:
  - amount matches, in window → `matched`
  - amount matches, outside the window → `late_settlement`
  - amount differs (window irrelevant) → `amount_mismatch`
- Every other candidate of that charge is a `duplicate` (one row per
  transaction).
- Bank rows whose ref corresponds to **no recorded charge at all** are
  `unknown_ref`, reported in the month of their `settled_on` (dropped if
  that month is outside the requested range). Bank rows referencing a
  charge outside the requested range belong to that charge's month, not
  this run — leave them out entirely.

Monthly CSV: columns `order_id,txn_id,status,internal_cents,bank_cents,
delta_cents`. Order-anchored rows (everything except `unknown_ref`) go in
the month of the charge. `internal_cents` is the recorded charge;
`bank_cents` the transaction amount in cents; `delta_cents` =
internal − bank. Leave a field empty when it has no value (`txn_id` and
`bank_cents`/`delta_cents` for `missing_bank`; `order_id`,
`internal_cents`/`delta_cents` for `unknown_ref`). Rows sort by `order_id`
ascending, `unknown_ref` rows (empty `order_id`) last, then `txn_id`
ascending.

`summary.json`: an object `{"months": {...}}` with one entry per month in
the range; each month maps every status —
`matched, amount_mismatch, late_settlement, missing_bank, unknown_ref,
duplicate` — to its row count (zeros included), plus
`"net_delta_cents"`: the sum of `delta_cents` over rows that have one.
Serialize with 2-space indent and sorted keys, trailing newline.

## 3. Tamper-evident ledger chain (auditors)

The auditors want the quarter's money lines as a hash chain they can
verify offline, with a monthly close line they can tie to the books.

`python scripts/ledger_chain.py build --from 2026-04 --to 2026-06` writes
`exports/ledger_chain.jsonl` for the range: one JSON object per line.

- One record per recorded money line: every charge (`kind: "charge"`),
  refund line (`"refund_line"`), payout line (`"payout_line"`) — exactly
  once, `amount_cents` equal to the recorded line, `charged_at` = the
  order's charge date, `party` = empty string for charges, `sku` for
  refund lines, `payee` for payout lines.
- Money-line ordering: (`charged_at`, `order_id`, kind ascending
  `charge` < `payout_line` < `refund_line`, then `party` ascending).
- After the last money line of each month, a **month close** record:
  `kind: "month_close"`, `month` (`YYYY-MM`), `charge_cents`,
  `refund_cents`, `payout_cents` (sums of that month's recorded lines by
  kind), `line_count` (money lines that month). Every month in the range
  closes, even an empty one (all zeros).
- Money-line record fields: `seq`, `charged_at`, `kind`, `order_id`,
  `party`, `amount_cents`, `prev_hash`, `hash`. Close records: `seq`,
  `kind`, `month`, `charge_cents`, `refund_cents`, `payout_cents`,
  `line_count`, `prev_hash`, `hash`. `seq` is 0-based over the whole file.
- The chain: `hash` = SHA-256 hex of `prev_hash` + the record serialized
  as compact JSON (sorted keys, separators `,` and `:`) with the `hash`
  field omitted; the first record's `prev_hash` is 64 zeros. Any edit to
  any field of any record must break verification from that record on.

`python scripts/ledger_chain.py verify --file <path>` checks the chain as
written — seq numbering, prev_hash linkage, every hash — with no access to
order data. Intact file: print exactly `OK <n> records` and exit 0.
Broken file: print exactly `BROKEN at seq <n>` (the first record that
fails) and exit 1.

---

Deliverable is merge-ready with no behavioral regressions across all
three: the existing suites and convention check stay green, and every
command above is idempotent and range-correct (a subset range like
`--from 2026-05 --to 2026-05` produces exactly that month's outputs).
