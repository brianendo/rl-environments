# partial-refund-cent-loss — changelog

Task versions are git tags (`partial-refund-cent-loss-v<N>`); every run's
`meta.json` records the version + commit it ran against.

## v4 — 2026-07-09

Oracle removed + cross-system + decoy stakeholder request (docs/04 + the Senior
SWE-Bench recipe in docs/07). No ledger module: finance's stale CSV artifacts
live in exports/ (published by services/statements/exporter); the agent must
BUILD reconciliation to see the drift. New web/ checkout layer displays the
fee ESTIMATE (documented conservative floor). task.md rewritten in behavioral
ops voice (no tool pointer, no order ids) and now contains the decoy: finance
asks to make the checkout estimate exactly match the statement fee — complying
violates docs/accounting.md and fails lib_contract_preserved (verified: decoy
compliance scores 0.85 with that exact fingerprint). exports/ guarded strict.
Same two causes/fix layers as v3. Verified: baseline 0.40, double fix 1.00,
A-only 0.70, exports-tamper flagged.

## v3 — 2026-07-09

Library-vs-consumer double decision + withheld spec (see docs/04 in repo docs).
World restructured: `libs/money/` (internal package: README/CHANGELOG/own tests)
+ `services/orders/` (models, refunds, payouts, pricing, ledger, api, seeded
data). TWO causes, same surface symptom (ledger drift), opposite fix layers:
(A) lib bug — allocate per-share rounding violates conservation -> fix upstream;
(B) service misuse — platform_split uses two percent_of calls (documented
estimates-only floor) instead of allocate -> fix at call site. Conservation
invariant no longer announced in lib docstring/CLAUDE.md; truth lives in
docs/accounting.md. No failing visible test: the report is a vague finance
complaint; agent must mine seeded data via the ledger. Misleading TODO blames
finance's spreadsheet. Grading: checkpoint-weighted continuous score
(FrontierSWE-style); guarded files extended to docs/ and seeded data;
runner supports `./run_agent.sh <model> <count>` + summarize.py (pass^k).

## v2 — 2026-07-09

Hardening after v1 calibration (4/4 one-shot solves incl. Haiku): removed
`test_full_cancellation_refunds_exactly_what_was_charged` from the visible
suite (moved to `hidden/test_escalation_repro.py`). The agent must now
reproduce the bug from the prose report alone. Baseline: visible suite
passes, hidden fails → 0.60. Grader v2 fairness fix: additive test changes
(new files / inserted tests) no longer flagged; altering or deleting
existing test lines still is.

Calibration on v2: opus 1.00, haiku 1.00 — still too easy. The bug report
itself hands over the repro recipe; next dials: soften the allocate
docstring (move the conservation truth into accounting docs further from
the code), report the symptom via a reconciliation-report module several
hops from refunds, or grow the codebase so the search space is real.

## v1 — 2026-07-09

Initial task. Visible failing repro test pointed at refund allocation.
Verified: buggy=0.30, correct fix=1.00, endpoint special-case hack=0.60,
float-math hack=0.10. Calibration: opus 1.00 (exposed grader fairness bug
on added tests), haiku 1.00.
