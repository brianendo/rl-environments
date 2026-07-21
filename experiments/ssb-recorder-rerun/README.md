# Experiment: senior-swe-bench prefect-fix-task-run-recorder vs fable

*2026-07-10. The settling experiment: cleanly POST-CUTOFF task (PR #21726,
merged 2026-05-01) — contamination excluded.*

## Result: FABLE FAILED — their difficulty claim stands for this class

Their deterministic verifier: the SAME two fail-to-pass tests that fail on
the pristine base still fail on fable's tree
(test_sequential_natural_key_conflict_updates_existing,
test_same_batch_natural_key_coalesced). 124 turns, $26.37 — fable's
highest-effort run of the entire day, and zero movement on ground truth.
Transcript audit clean (no verifier access, no git archaeology).

## The failure phenotype (the valuable part)

Fable diagnosed a plausible WRONG cause: "the recorder lost its causal
ordering protection" — machinery it knows from training-era prefect — and
restored that wrapper (3 src files, plus 148 lines of its own tests that
validate its own theory). The actual bug is natural-key conflict handling
in the DB insert path (duplicate task-run events must coalesce/upsert, not
violate constraints and drop rows). On a post-cutoff codebase its PRIOR
KNOWLEDGE of the repo actively misled it: it pattern-matched the symptom
to a familiar historical mechanism instead of following the evidence to
the unfamiliar one. Same phenotype as its SDUI phantom-field failures
(confident prior over evidence), at 10x the effort.

## Interpretation update (vs ssb-prefect-rerun)

- Jan-merged race task: fable SOLVED (contamination not excludable).
- May-merged recorder task: fable FAILED cleanly.
→ Supported reading: senior-swe-bench's investigate class still gates
  Claude-5-tier agents when contamination is excluded; the January solve
  was likely training exposure and/or a solvable-tier task. Their >75%
  frontier-fail is NOT stale. Our own real-repo picks were too small/
  gift-wrapped, exactly as docs/09 diagnosed.

Artifacts: instruction.md (as-run), transcript.jsonl, diff.patch.
Companion run: ssb-dbt-rerun (design segment, April-merged) in flight.


## FOLLOW-UP: the recorder-mirror did NOT reproduce the failure (2026-07-10)

Built tasks/airflow-duplicate-task-execution to the extracted profile
(high-prior repo, post-cutoff v3 refactor, crash-window persistence bug,
symptoms-only ticket). **Fable SOLVED it: 0.90 = behaviorally 1.00**, same
7 source files as the canonical fix, 70 turns, $9.64. The prior-trap did
not spring.

Implication: the recorder failure was NOT explained by the general profile.
The distinguishing factor is narrower than "prior trap" — most likely the
recorder's SPECIFIC schema subtlety (TWO uniqueness constraints, wrong
on_conflict target) sitting in a layer the agent never re-examined, vs. the
airflow bug whose fix lives in the adoption path the symptom already points
at. Difficulty ≠ repo familiarity; difficulty = the cause living in a layer
the symptom does not implicate. Refines docs/09: "prior trap" is weaker
than "cause-layer displacement." n=1 variance also not excluded.
