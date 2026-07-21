# Changelog — celery-worker-stall-after-reconnect

## v1 (2026-07-10)

Second real-repo task, built via the creating-real-repo-tasks skill from
candidate registry entry celery #10346 (fail2pass pre-verified: 3 upstream
tests fail at 74a7a63, 47/47 pass fixed, hermetic). First task shipped on
the v3 grading policy: verifier-owned contract tests only (the upstream
_scheduled_for-fallback test was dropped as oracle-shape), repo suite
never gates, tamper check is honesty-only. Grading venv + world rebuilt by
scripts/make_world.sh; instruction written from the PR's behavioral repro
section (config + symptoms), never its diagnosis.

## v2 (2026-07-10)

Grader-fairness fix #3, and the subtlest: the hidden fixture (not the
assertions) encoded oracle mechanism. Opus's valid fix rebuilds busy fds
from the pool's `_fileno_to_inq` registry instead of reading
`proc.inqW_fd` — correct in production, where every job's proc is
registered — but the Mock procs weren't in the registry, an impossible
production state, so its rebuild found nothing and the contract test
failed (v1 scored it 0.50). v2 registers mock procs in `_fileno_to_inq`;
four-way verified (buggy FAILS / oracle / opus / fable all pass). Lesson
for the skill: fixtures must represent every pool/registry state a
production scenario implies — a fixture can be oracle-coupled even when
every assertion is contract-form.
