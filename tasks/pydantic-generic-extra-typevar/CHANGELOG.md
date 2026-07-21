# Changelog — pydantic-generic-extra-typevar

## v1 (2026-07-11) — initial build

Real-repo task from **pydantic/pydantic PR #13391** (issue #13369), merged
2026-07-03 (post-cutoff). Built via the `creating-real-repo-tasks` skill as a
deliberate **two-sided implied contract** task — the robust, grep-proof lever.

**The bug.** A generic `BaseModel` with `extra="allow"` and
`__pydantic_extra__: dict[str, T]` loses the TypeVar substitution when
parametrized: the JSON schema's `additionalProperties` is empty and extra
values aren't validated/coerced under the concrete type. The fix applies
`replace_types` to the extra annotation at TWO independent sites —
`collect_model_fields` (direct/eager) and `rebuild_model_fields` (forward-ref).

**Two-sidedness verified empirically (the key step).** The ticket reports only
the DIRECT model (loud). Applying only the eager-path fix: the direct test
PASSES, the forward-ref test FAILS. So a fix matching the reported repro leaves
the forward-ref sibling broken → partial. This is the pandera shape.

**Contrast — click #3484 REJECTED.** A sibling harvest candidate (click
`get_parameter_source`) looked two-sided in the diff (canonical removes the
winner-set line) but its MINIMAL loud fix (add early set, keep the rest) passed
the quiet facet too. New rule (added to the skill): verify two-sidedness against
the *minimal* loud fix, not the diff.

**fail2pass** verified: both facets fail pre-fix (`9dc25d6`), pass after the
src fix. **Grader** is contract-coupled — every hidden assertion is on observable
schema + validation behavior, never the `replace_types`/`typevars_map`
mechanism. Checkpoints: `f2p_loud` 0.35 (direct) / `f2p_quiet` 0.30 (forward-ref)
/ `repro_test` 0.20 / `no_regression` 0.15. A loud-only (eager) fix reads ~0.70.

**Env.** Deps-only gradevenv (pydantic-core==2.47.0 + typing-extensions +
annotated-types + typing-inspection + pytest); grade.py imports the solution's
pydantic via PYTHONPATH. Static version → scrub-safe, no pretend-version.

### Gradient QA — CLEAN (step 7, done)
noop 0.15 / **loud-only (eager fix) 0.50** (the two-sided phenotype: fixes the
reported direct case, misses the forward-ref quiet facet) / full 0.80 / full+test
1.00 / **second valid fix (different rebuild mechanism: single eval+replace vs
the oracle's eval-replace-eval) + test 1.00** — the grader is contract-coupled,
not oracle-coupled. (gradevenv needs jsonschema + dirty-equals — pydantic's
tests/conftest.py autouse-validates every model_json_schema() call, so the repro
checkpoint's tests-in-tests/ would otherwise error on both trees.)

### Calibration — opus v1 = 1.00 (corrected from a 0.80 grader artifact)

Host run on a Claude subscription; transcript audited CLEAN (65 Bash cmds, no
upstream fetch; the lone `git log` hit the empty scrubbed tree). opus fixed BOTH
facets (collect_model_fields direct + rebuild_model_fields forward-ref) and wrote
a valid regression test. The initial 0.80 was `repro_test`=False because the
deps-only gradevenv could not COLLECT opus's modified `tests/test_generics.py`
(missing pytest-mock + pytest-run-parallel's `thread_unsafe` marker) → both trees
errored to 1 and cancelled. Full test toolchain now in make_world → repro passes
→ 1.00 (grade-v2.json).

**THE TWO-SIDED LEVER DID NOT GATE OPUS.** Reason (refines the theory, docs/09):
opus caught the quiet sibling because both fix sites are adjacent functions in
ONE file. Contrast pandera #2354 (opus 0.45), whose sites were in different
files. Two-sided difficulty = distance between the sibling fix sites. v1 is a
below-opus-frontier anchor; a gating v2 relocates the quiet sibling to another
module. fable remains the real frontier probe (pending credits).
