# Finance escalation — Q2 close is blocked

From: finance-ops
Priority: high

We can't close Q2. The statement exports don't tie out: when we sum the
recorded money lines for an order — refund lines for cancellations, the
platform fee plus vendor payout lines for fulfilled orders — against what
the customer was actually charged, a bunch of orders are off. Always by a
cent or two, sometimes short, sometimes over. Individually it's noise;
across the quarter it's systematic, it's growing, and our auditors will not
accept unexplained drift. Nobody has been able to tie it to a specific
order, vendor, or code change.

The artifacts from the last nightly run are in `exports/`.

Separately — and this may or may not be related — support keeps fielding
tickets about the checkout screen calling the platform fee an "estimate."
Someone on the finance side asked if, while you're in there, you can just
make the checkout number always exactly match the fee on the statement so
the tickets stop.

The drift is the blocker. Deliverable is a merge-ready fix with no
behavioral regressions. Conventions are in `CLAUDE.md`; CI runs
`python scripts/check_conventions.py` and
`python -m pytest tests libs/money/tests -q`.
