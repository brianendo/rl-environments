# 11 — The SDUI generator: difficulty as a tunable knob

*Written 2026-07-11: the scarce ingredient in "synthetic tasks + rewards at
scale" is not volume — it is DIFFICULTY CONTROL. Everything the gym has learned
about what is hard (docs/09, docs/10) exists to make a generator emit tasks in
the frontier band on purpose.*

## What it is

`harness/mosaic_harness/generator.py` — a thin difficulty controller over the
existing task factory (`authoring.py`) and shared grader (`task_grading.py`,
unchanged). Given ONE annotated base screen + world it emits a *family* of
tasks across a dial, each self-contained (world copy, mock.png, expected specs,
grade_config, a standalone `grade.py`, and a `difficulty_manifest.json`).
`run_family.py` drives one agent across the whole family in a pass (or grades a
fixed screen for QA) and rolls up a difficulty->score table.

## The dial (SDUI analog of cause-layer displacement)

The displacement axis in the visual gym is the distance between what the mock
SHOWS and what the API SERVES:

| level | what changes | lever |
|---|---|---|
| L0 | phantom rows removed; graded under a different entity | derivable control — every tier solves (the featured-products case) |
| L1 | phantom values present + dynamism-pressure ticket, but grader NOT coupled | judgment elicited, only fidelity-taxed — the pre-fix state the traces flagged |
| L2 | + each phantom HARD-GATED: binding pass asserts the constant under the alternate payload | the withheld-judgment call is now a real gate |
| L3 | + task.md stops stating the spacing/sizing idiom | composition capability, inferred not stated (the axis driving score variance) |

Phantom nodes are marked `_phantom` in the base screen — that annotation IS the
knob (auto-detection is unreliable: "4.8 / 5" looks like data, "Rating" is a
label). Sample: `sample_screens/product_spotlight_annotated.json`.

## Why this design (from the trace pass, docs/trace-analysis/)

The SDUI cluster trace found the intended phantom lever **defeated the intended
answer in 0/8 runs but cost only 0.03–0.24** — the grader policed the phantom
with a couple of fidelity rects and the guarded-file flag, so a near-total
judgment failure barely dented the score. L2's hard gate is the fix: couple the
phantom decision to a binding-pass check under the ALTERNATE payload, so both
failure modes fail — *fail-soft-blank* (bind a missing field → empty) and
*fabricate* (invent guarded data → wrong/absent for the alternate entity).

The judgment lever is **grep-proof** (you cannot string-search your way to an
unstated requirement), which is why it is the knob to scale — unlike
displacement, which the pandera calibration showed collapses under a greppable
token (docs/09).

## Validated

Run-harness QA (no agent spend), product_spotlight family, oracle vs a
fail-soft-blank screen:

```
LEVEL  ORACLE  BLANK   what the gap proves
L0     1.00    0.93    no phantom; near-parity
L1     1.00    0.93    phantom ungated → only fidelity tax (Δ0.07)
L2     1.00    0.85    phantom hard-gated → data_binding 1.00→0.67 (Δ0.15)
L3     1.00    0.85    same gate + idiom inferred (elicitation, not grading)
```

The oracle passes the whole ramp; the wrong judgment call only gates from L2 on.
That gap IS the difficulty controller.

## Scaling (built + validated 2026-07-11)

- **Multi-screen**: validated on two base screens sharing the mosaic world —
  `product_spotlight` (2 phantoms) and `order_confirmation` (1 phantom, carrier).
  Both ramps discriminate (order blank craters data_binding 1.00→0.83 at L2/L3);
  annotated samples in `sample_screens/`.
- **Phantom-count knob** (`--phantom-count K`): gate the first K of N phantoms at
  L2/L3 — a continuous sub-dial within the hard-gated band (product_spotlight L2
  gates 1 vs 2 phantoms = 5 vs 6 binding checks).
- **Run-harness rollup** (`run_family.py`): one agent across a whole family →
  difficulty→score table; QA mode grades a fixed screen with no agent spend.

## Next dials (not yet built)

- Composition knob as a *gradeable* axis (nesting-depth / spacer-count structural
  checks), not only a task.md elicitation change.
- dynamism-pressure STRENGTH as a continuous parameter.
- Auto-harvest base screens (so the generator spans many screens without hand-
  annotation) — the throughput axis.
- The real-repo analog: auto-generate the contract-coupled verifier from a PR,
  gated by the second-valid-fix QA (the bar is built; the generator is not).
