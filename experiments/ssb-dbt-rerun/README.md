# Experiment: senior-swe-bench prefect-feat-dbt-per-node-hardening vs fable

*2026-07-10. Design-segment task (4 origin PRs, merged 2026-04-22 —
post-cutoff, contamination excluded). $49.64, 161 turns — fable's largest
run of the day.*

## Grading method

Their design tasks have no fixed verifier — an LLM validation agent writes
tests at grade time from validate/validation_spec.toml (5 stories, 9 test
cases) against the agent's DISCOVERED API. We executed that role by hand:
test_stories.py implements every story procedure verbatim (from the spec,
never the oracle). Harness QA: the story tests pass 9/9 on THEIR oracle
tree and fail appropriately on pristine — validated before grading fable.
(One authoring bug found+fixed during QA: str vs Path project_dir.)
Host adaptations disclosed: /repo/prefect container paths rewritten.

## Result: 8/9 — FAILED under their story-gated scoring

Fable implemented 4 of 5 features completely (default-raise with artifacts
preserved, opt-out returns legacy dict with error/skipped semantics
[API: raise_on_failure], test-edge cache fix, persisted graph edges).
It failed plan_stdout_is_clean on the no-match-selector case: it silenced
dbt's console by discarding ALL output — including the genuine "selection
matched no nodes" warning that must still surface. The spec explicitly
anticipated this exact wrong shape.

## The phenotype, consistent across the day

A two-sided contract ("suppress noise BUT preserve signal") where fable
satisfied the loud half and missed the quiet half — the same
judgment-under-subtlety failure as the SDUI phantom-field tasks and the
recorder task's plausible-wrong-cause. Effort was not the constraint
($50, 161 turns); calibrated discrimination was.

## Series verdict (3 reruns)

- Jan-merged race bug: SOLVED (contamination not excludable)
- May-merged recorder bug: FAILED decisively (wrong root cause, $26)
- Apr-merged dbt design: FAILED on 1/9 stories (subtlety, $50)
→ senior-swe-bench's difficulty holds 2-for-2 on clean post-cutoff tasks
  against a Claude-5-tier agent, in BOTH segments (investigate + design).
  Their recipe is validated; docs/09's escalation path is the right map.
