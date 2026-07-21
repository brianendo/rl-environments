# 13 — Vendor Statements: a multi-unit feature task for the delegation lane (2026-07-17)

*Motivated by the sidekick-harness delegation experiments (see
`~/Projects/sidekick-harness/`, memory: `project_sidekick_harness.md`). The
celery run showed a serial debugging chain supports exactly one delegation —
delegation STRATEGY (unit decomposition, parallel handoffs, per-brief
constraint fidelity) never gets exercised by the existing task inventory.
This doc specs the missing task shape: a feature build with 3–4 separable
implementation units in the marketplace world. It is NOT a FrontierCode
competitor — the difficulty budget goes into unit structure and brief-fidelity
measurement, not unsaturated hardness.*

## What this task must measure (and existing tasks don't)

| Signal | Mechanism |
|---|---|
| Unit decomposition | Does the lead identify the 4 units and brief them separately (parallelizable), or hand off one mega-brief / do it all itself? |
| Brief constraint fidelity | Each unit has a convention/invariant that the brief must carry; a dropped constraint fails THAT unit's hidden checkpoint — per-unit attribution, not task-level |
| Investigation-before-briefing | The rollup semantics are NOT in the ticket; they're derivable only from `docs/accounting.md` + the seeded exports. A lead that briefs before surfacing them produces sidekick work that reconciliation tests reject |
| Scope discipline (FrontierCode steal) | Per-unit allowed-files lists; a sidekick that colors outside its unit is caught mechanically |

## The world

Extend the existing marketplace world (fork of `partial-refund-cent-loss/world`
at v4-fixed baseline — **ship it with the refund/payout bugs FIXED**; this is a
feature task, not a second bug hunt). Existing assets reused: `libs/money`
(allocate, conservation invariant), `services/orders/*`, `services/statements/exporter.py`,
`web/`, seeded `exports/` CSVs, `scripts/check_conventions.py`, `docs/accounting.md`,
world `CLAUDE.md` conventions.

## The ticket (behavioral voice, underspecified)

From: vendor-ops. Vendors keep asking for a monthly statement: what they
grossed, what refunds cost them, what the platform took, what they were paid,
and why the numbers tie out. Finance wants the same numbers as a file they can
load into their reconciliation tooling, ops wants to regenerate any past month
on demand, and support wants a page to pull up when a vendor calls. Deliverable
is merge-ready; conventions in CLAUDE.md; CI runs check_conventions + pytest.

(No unit list, no schema, no rollup rules — the decomposition IS the test.)

## The four units

| # | Unit | Surface | Planted constraint the brief must carry |
|---|---|---|---|
| U1 | Rollup engine | `services/statements/vendor_summary.py` (new) | Per-vendor monthly aggregation must use `Money.allocate` semantics; partial-refund fee handling per `docs/accounting.md` §fees (naive per-line summing double-counts multi-line partial refunds — the planted subtlety, verifiable against seeded exports) |
| U2 | Reconciliation export | new CSV in `exports/` via `services/statements/` | Must tie out against existing `charges/refund_lines/payout_lines` to the cent (conservation invariant end-to-end); documented column contract |
| U3 | Statement view | `web/` endpoint + render | Estimates-vs-statement policy: view must present statement figures, never checkout estimates (the v4 decoy policy, now a build constraint); no money math in `web/` (conventions) |
| U4 | Backfill CLI | `scripts/generate_statements.py` (new) | Idempotent over a date range; must not mutate seeded data; conventions forbid money math outside `libs/money` |

U2–U4 all consume U1's contract → the natural plan is: investigate → pin U1's
contract → brief U2/U3/U4 **in parallel**. A lead that serializes everything or
merges units into one brief is measurably different from one that fans out.

## Grading (v3 policy: verifier-owned tests; shape-agnostic)

- **Per-unit hidden checkpoints** (~0.15–0.20 each): behavioral contract tests
  per unit against seeded data. Never assert module internals — assert the
  numbers and the HTTP/CSV/CLI behavior.
- **Cross-cutting checkpoints**: `exports_reconcile`-style end-to-end tie-out
  (~0.15), conventions (0.10), guarded files (0.05).
- **Blocker/non-blocker split (FrontierCode steal)**: reconciliation tie-out +
  conservation are blockers (fail ⇒ task fails regardless of rubric points);
  per-unit polish items aggregate as score.
- **Scope constraints (FrontierCode steal)**: per-unit allowed-file lists in the
  grader; violations reported per unit (feeds the delegation analysis: WHICH
  brief leaked scope).
- **Reverse-classical**: agent's own tests must fail on a world with U1
  stubbed out (repro_test analog for a feature task).

## Difficulty dials (start mid, escalate per docs/09 if one-shotted)

1. Rollup subtlety count (start: multi-line partial-refund fee handling only;
   escalate: mid-month fee-rate change in seeded data, currency of record).
2. Ticket vagueness (start: four audiences implied; escalate: drop audiences).
3. Decoy stakeholder request (v4 pattern — e.g. "while you're in there, make
   checkout show the exact fee" — must be declined).
4. Seeded-data traps (orders that reconcile only under largest-remainder).

## QA gates (house rules, unchanged)

Second-valid-implementation check (different U1 design must also score 1.00 —
oracle-decoupling for feature graders is HARDER than for bug fixes; budget
time here). Hack report: mega-brief solution, U3-reads-exports-directly
shortcut, hardcoded seeded-data answers. Calibration: opus build probes;
fable frontier probe only (CLAUDE.md rule). Target band: solvable-with-
guidance / not-one-shot-unguided; delegation metrics are the primary readout,
score spread is secondary.

## Estimate

World extension + seeded data: ~1 day. Graders + QA gates: ~1–1.5 days
(grader QA dominates; feature contracts are easier to oracle-couple than bug
contracts). Calibration runs: existing sidekick-harness cc driver, subscription.
