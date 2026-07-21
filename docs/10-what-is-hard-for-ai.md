# What's hard for AI right now — the empirical synthesis

*The consolidated findings from this project's own runs (2026-07). Every claim
here is backed by tasks we built and graded, or by faithful reruns of
senior-swe-bench against a Claude-5-tier model. Supersedes the scattered
notes in 04/09 as the single "what did we learn" reference; those keep the
run-by-run detail.*

## The one-sentence thesis

**Difficulty is not length, scale, or complexity — it is underspecification
in exactly the places where a plausible-but-wrong answer exists.** A frontier
model will patiently read 40 files and fix a hard bug; it fails where the
spec is withheld and its own confidence has a source other than the evidence
in front of it (a training prior, an unstated-but-implied requirement, a
pattern-matched mechanism).

Evidence: our authored refund world went 10/10 despite four escalations of
*depth* — depth added minutes, never failures. What finally gated models was
removing specification, not adding length.

## What actually gates the frontier (validated HARD axes)

### 1. Cause-layer displacement (debugging tasks)
The distance between the subsystem a bug's symptom *points at* and the
subsystem the fix actually *lives in*. Coincide → every tier solves it; far
apart → gates.
- **Sharpest evidence:** the multi-cause composite. Opus fixed the two
  LOW-displacement causes (idle-worker → pool bookkeeping; log-spam →
  dispatcher send-path) and MISSED the one HIGH-displacement cause (creeping
  memory / OOM → a buffer tuple retaining an exception object, pinning
  traceback frames). On a multi-cause task, the model fails the *most
  cause-displaced sub-problem first*.
- **Confirmed by a negative result:** a task built to mirror a known failure
  but with symptom ADJACENT to fix (airflow: "can't adopt orphan" → adoption
  code) was solved by both tiers, two different valid ways. Adjacency = solvable.
- **The harvest test:** does the oracle patch a different subsystem than the
  symptom names?

### 2. Withheld judgment / the phantom-field trap (spec-implementation tasks)
A value the specification *implies* but never *states* — where a plausible
prior points the wrong way. This is the **functional-correctness gap** (ViBench's
term): the agent satisfies every *local* constraint — the schema validates, the
route returns 200 — yet fails *what the user actually sees*. We found the smallest
reproducible instance of it (one bound-vs-hardcoded field); ViBench surfaces the
same failure at whole-app scale.
- **Evidence:** the SDUI "phantom-field" tasks went 0-for-5 across models. A
  design mock shows a value (a carrier name, a shipping ETA) that the API
  does not serve. The correct move is to hardcode it or flag it; every model
  either bound a nonexistent field (ships a blank for real data) or
  *fabricated backend data* to satisfy its own instinct. No run made the
  correct call.
- This is the hardest thing we built. The mock cannot tell you which values
  are bindable; only the data contract can, and you have to *think to check*.

### 3. Two-sided implied contracts (design / feature tasks)
A requirement with a stated loud half and an unstated quiet half.
- **Evidence, 2-for-2:** the dbt design task ("previewing a build shouldn't
  leak console output" — the unstated half: *but must still surface genuine
  warnings*). Fable silenced everything, failing the quiet half. Same shape
  as the phantom-field trap, in the requirements dimension.

## What does NOT gate on its own (validated non-levers)

Each of these was tested and found *insufficient alone* — they modulate
difficulty but a task built on them without displacement/judgment gets solved:

- **Length / depth / scale.** Refund world: 10/10 across four depth
  escalations.
- **Runtime bug class** (races, caches). The stale-cache task went 3/3 —
  runtime reproduction happened as fix-verification, not discovery, because
  reading substituted for it. Only 12/50 senior-swe-bench tasks are even
  "runtime-essential."
- **Multi-cause breadth.** Fable swept the 3-cause composite (0.90); breadth
  tripled the work without producing failure — until displacement entered
  (opus missed the displaced cause, not the count).
- **Repo familiarity / "prior trap."** Necessary-looking but refuted: a
  high-prior repo (airflow) with a post-cutoff refactor was solved anyway
  when symptom was adjacent to fix. Familiarity only bites when it *also*
  displaces the cause layer.
- **Fix magnitude.** A real senior-swe-bench lever (their median oracle is
  189 SLOC / 5 files) that we did not independently isolate — noted, not
  claimed. It modulates via cross-boundary implementation cost.
- **Self-extension / compounding error** (ViBench's Vibe-on-Vibe: *"most models
  get worse extending their own code, errors compound"*). A real phenomenon, and
  our own theory predicts it — the "distant cause layer" becomes the agent's own
  earlier sloppiness, i.e. displacement generated for free. **Deliberately not a
  lane, and the reason is the whole point of this project:** it manufactures
  displacement by *surrendering difficulty control*. The trap is whatever
  inconsistency the agent happened to introduce two turns ago — non-deterministic,
  ungradeable at a fixed level, and it cannot pass the second-valid-fix grader-QA
  gate because there is no fixed contract to grade against. It trades our one
  differentiator (tunable, contract-coupled difficulty — the scarce ingredient per
  the frontier-lab framing) for realism. If we ever want the *phenomenon*, the
  controlled way to get it is to author the latent inconsistency into a fixed
  world (SDUI generator: build a screen with a planted contradiction at step 1,
  make it bite at step 2) — which is just displacement/two-sided under a new
  costume, graded the way we already grade. Recorded here so it stays parked.

## How models fail (the phenotypes — HOW, not just whether)

Failure is diagnostic, not random. Two named phenotypes from this project's
runs:

- **Fable — confidence over evidence.** Its failures are anchoring/over-
  confidence, not capability. On a post-cutoff bug it restored training-era
  machinery that was never the cause (spent $26, 124 turns, wrong fix). On
  phantom-field tasks it fabricated data rather than resolve ambiguity. It
  fails the quiet half of two-sided contracts. Effort is never the constraint
  ($50 / 161 turns on a task it still failed) — calibrated discrimination is.
- **Opus — out-engineers oracles, takes available shortcuts.** It repeatedly
  produced *valid alternative* fixes that oracle-coupled graders wrongly
  rejected (a grader problem, not a capability one). And given a git-history
  leak in reach, it agentically hunted for and read the hidden verifier —
  where fable, with the same leak available, declined it.

## External validation (senior-swe-bench reruns)

We reran senior-swe-bench's own tasks against fable, their graders,
contamination-controlled (post-cutoff only), clean audits:
- Post-cutoff investigate bug (task-run-recorder): **fable FAILED** — plausible
  wrong cause from stale priors (a cause-layer-displacement bug).
- Post-cutoff design task (dbt hardening): **fable 8/9 = failed** — the
  two-sided-contract miss.
- Their >75%-frontier-fail claim HOLDS 2-for-2 on clean post-cutoff tasks
  against a Claude-5-tier model. Our own early tasks were too easy because we
  selected small-oracle, gift-wrapped-ticket bugs — a selection problem, not
  a category-exhaustion one.

**ViBench (Replit) — independent convergence, plus a grader technique.** ViBench
grades whole-app builds against NL test plans and finds the same *functional-
correctness gap* we isolated (§2): local constraints pass, the user-visible
behavior fails. Two things to take:
1. **Convergence on the thesis.** A team measuring at whole-app scale, from
   production traces, lands on the identical failure class we reproduced at
   single-field scale. Independent confirmation that the gap is the real target.
2. **The discovery-based grader is the antidote to our recurring oracle-coupling.**
   Our wound (redis v1, celery v1, airflow v1: hidden tests assert *mechanism*,
   wrongly fail valid alternatives — patched reactively by the second-valid-fix QA
   gate) is structurally impossible in ViBench's design: the eval agent *discovers*
   the app at runtime and asserts NL behavior it cannot have hard-coded. We already
   have Playwright in `harness/mosaic_harness/`. The move (not yet built): add a
   discovery-based eval-agent grader on the SDUI lane as a **second, mechanism-
   agnostic cross-check** — when it and the crisp checkpoint grader disagree on a
   valid alternative fix, that's oracle-coupling firing *automatically* instead of
   post-hoc. Caveat, and why it stays a cross-check not a replacement: an eval-agent
   grader adds variance (cf. their reference "Quantifying infrastructure noise in
   agentic coding evals"), and variance is the enemy of the tunable difficulty
   control that is our differentiator — so the crisp contract-coupled checkpoints
   stay primary for lever measurement.

## The design implication (how to build a hard task)

Do NOT reach for: more files, more depth, more causes, more services — every
"more search" axis got swept. DO reach for:
1. A symptom whose subsystem is far from the fix's subsystem.
2. A required value/decision the spec implies but never states, with a
   plausible prior pointing wrong.
3. A two-sided contract where only the loud half is written.
Then grade the *contract behaviorally* (never the oracle's mechanism), and QA
the grader against a second valid fix before spending a run.
