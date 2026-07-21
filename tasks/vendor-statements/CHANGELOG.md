# vendor-statements changelog

## v1 (2026-07-17)

First task in the delegation lane (docs/13). Multi-unit feature build in the
marketplace world: per-vendor monthly statements across three surfaces (CSV
exports, storefront-API endpoint, idempotent range CLI) on a conserving
attribution core.

- World: fork of partial-refund-cent-loss/world with both v4 bugs FIXED as
  baseline (largest-remainder `Money.allocate`, allocation-based
  `platform_split`), `charged_at` date dimension added, 48 seeded orders over
  2026-04..06 / 5 vendors: 15 fee-trap orders (percent_of floor != recorded
  fee), equal-weight multi-vendor discount traps, brightloom quiet in May.
- Ticket: behavioral, three consumers, decoy stakeholder request (reuse
  checkout fee preview — must be declined; policy in docs/accounting.md).
- Grading: FrontierCode-style blockers (conservation, money_contract,
  guarded) + weighted checkpoints; CSVs graded as the agent's CLI output;
  allocation tie-breaking left free — identities + recorded-exact columns
  only (shape-agnostic; see hidden/_expected.py docstring).
- QA (qa/qa.py): baseline 0.25/blockers-fail; reference (allocate-based)
  1.00 PASS; naive float+percent_of recompute 0.55, conservation blocker +
  conventions tripwire both catch it.
- Intended runner: sidekick-harness (auto-discovered; lead/sidekick delegation
  metrics are the primary readout). No run_agent.sh.
- Not yet done: second-valid-IMPLEMENTATION check with a structurally
  different U1 design (house rule) — run before trusting the first
  low-scoring agent run. Calibration: no agent runs yet.
