# Changelog — litestar-dependency-only-data

## v1 (2026-07-12) — initial build

Real-repo task from **litestar-org/litestar PR #4833**, merged 2026-06-06
(post-cutoff), core maintainer. Built via `creating-real-repo-tasks` as a
**FAR-APART two-sided implied-contract** task — deliberately harvested against
the site-distance finding (pandera gated opus; pydantic did not, because
pydantic's sibling sites were co-located).

**The bug (two sites, different modules, same trigger).** When `data` (litestar's
request-body reserved kwarg) is declared only in a *dependency*:
- LOUD (`litestar/_openapi/path_item.py`): the request body is dropped from the
  OpenAPI schema (and not handled at runtime). The reported symptom.
- QUIET (`litestar/_kwargs/kwargs_model.py`): disagreeing `data` types across
  sources (handler+dependency, or two dependencies) are accepted silently instead
  of raising a config error. The unreported sibling, in a different module.

**Two-sidedness VERIFIED against the minimal loud fix** (not just the diff — the
click #3484 lesson): applying ONLY the `_openapi` fix passes the loud facet
(dependency-only schema + runtime) and leaves BOTH quiet type-mismatch facets
failing. fail2pass: all facets fail pre-fix (`7d7eba6c`), pass with the full fix.

**Honest caveat.** The quiet half is a config-validation concern on a different
observable channel than the loud half, so task.md states both symptoms
behaviorally (per harvest guidance). The gate is the module gap between the two
fix sites, not an unstated requirement — a weaker two-sided instrument than
pandera's clean loud/quiet split, but it satisfies the site-distance criterion.

**Grader** contract-coupled (observable schema dict / HTTP status / raise), never
the oracle's `_validate_data_field_definitions` mechanism. `f2p_loud` 0.35 /
`f2p_quiet` 0.30 / `repro_test` 0.20 / `no_regression` 0.15. A loud-only fix
reads ~0.70. Deps-only gradevenv (litestar's runtime deps + pydantic for the
schema plugin); grade.py imports the solution's litestar via PYTHONPATH; hidden
contract tests run `--noconftest` (self-contained, bypassing litestar's heavy
test-infra conftest).

### Gradient QA — CLEAN (step 7, done)
noop 0.15 / **loud-only (_openapi fix) 0.50** (two-sided phenotype: fixes the
reported dependency-only case, misses the quiet _kwargs type-validation) / full
0.80 / full+test 1.00 / **second valid fix (different loud mechanism: a generator
over dependencies vs the oracle's loop) + test 1.00** — grader is contract-coupled.
(repro runs `--noconftest`: litestar's tests/conftest.py imports a deep optional-
extras chain — redis/valkey/cryptography — so the agent's self-contained
regression test is run without it; polyfactory+pytest-mock cover existing-file
additions.)

### Calibration — opus v1 = 1.00 (DID NOT GATE)
Host run on a Claude subscription; transcript audited CLEAN (68 Bash cmds, no
fetch). opus edited BOTH modules and passed all four checkpoints — the far-apart
site distance did not gate it, because the quiet half was STATED in the ticket
(the type-mismatch validation is a separate concern that fairness forced into
task.md). Refined law (docs/09): two-sided gates opus only when the quiet half is
UNSTATED **and** far-apart — the pandera cell. This task is far-apart but stated.
Genuine solve (clean audit, repro buggy_failures=5), not an artifact.

### Pending
- fable calibration pending credits.
