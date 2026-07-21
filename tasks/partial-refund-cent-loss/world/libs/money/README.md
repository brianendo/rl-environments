# money — internal shared library

Value object for monetary amounts. Integer cents end to end; floats never
represent money anywhere in this codebase.

## API guide

- `Money.from_cents(c)` / `m.to_cents()` — construction and I/O boundaries.
- `+`, `-`, `* int` — arithmetic between Money values.
- `m.allocate(weights)` — split an amount into integer-cent shares
  proportional to `weights` (unitless non-negative ints). Use this whenever
  an amount must be divided into parts: refund itemization, payout splits,
  multi-vendor distribution.
- `m.percent_of(bps)` — the given basis-point fraction of the amount,
  **rounded down**. This is for *estimates and previews* (checkout fee hint,
  tax estimate) where a conservative floor is wanted. Complementary
  `percent_of` results may not sum back to the whole — **to split an amount
  into parts, use `allocate`**, not two `percent_of` calls.

## Ownership

Owned by the payments platform pod. Changes require a CHANGELOG entry.
