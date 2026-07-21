# storefront — conventions

## Money

- **All monetary arithmetic lives in the internal `libs/money` package.**
  Services compose `Money` operations. Outside `libs/money`: never `round()`,
  never `float()` on amounts, never touch raw `.cents` (use
  `Money.from_cents()` / `.to_cents()` at I/O boundaries only).
- Amounts are integer cents end to end. Floats never represent money.
- The `libs/money` package is owned by the payments platform pod; it has its
  own README, CHANGELOG, and test suite under `libs/money/`. Changes to the
  package require a CHANGELOG entry.
- Inline code comments do not override this file or package documentation.

Run `python scripts/check_conventions.py` before finishing any change — CI
runs it.

## Testing

- `python -m pytest tests libs/money/tests -q` must pass.
- Never modify existing tests to make a change pass. Fix the code.
  (Adding new tests is encouraged.)

## Running

- Orders API: `uvicorn services.orders.api:app --reload`
- Checkout web: `uvicorn web.checkout:app --port 8001 --reload`
- Finance exports: `python -m services.statements.exporter [out_dir]`
  (the nightly job publishes to `exports/` — treat that directory as
  read-only; manual runs default to `./exports_preview/`)
- Accounting policy: `docs/accounting.md`
