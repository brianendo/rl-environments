# Changelog — redis-cache-invalidation-hang

## v1 (2026-07-10)

First real-repo task (docs/07 Senior SWE-Bench recipe, studied against
snorkel-ai/senior-swe-bench-v2026.06). redis-py at the commit before
upstream PR #4014 (merged 2026-04-02, post-cutoff), history scrubbed;
instruction written from issue #3600 in behavioral ops voice, never from
the PR. Hidden fail2pass = upstream regression test, deliberately loosened
(extra mock side-effect slots, IN_PROGRESS assertion dropped) so
alternative valid fixes pass. repro checkpoint compares failure counts on
buggy vs fixed trees so env-dependent tests cancel out. World is rebuilt
from the pinned commit by scripts/make_world.sh (not vendored).

## v2 (2026-07-10)

Grader-fairness fix, forced by run 1. Opus produced a valid fix STRONGER
than the upstream oracle (adds an in-use guard against draining a socket
whose owning thread is mid-read — a race upstream left in — while also
covering the reported invalidated-during-drain case). v1's hidden test
rejected it: call-sequence mocks coupled to the oracle's double-get shape,
and Mock auto-attribute truthiness made the agent's `_in_use` check read
"busy". v2 rewrites the hidden checkpoint around a STATEFUL fake cache and
asserts only the behavioral contract (entry gone after drain ⇒ command
reaches the wire), verified three-way: pre-fix world FAILS, upstream oracle
passes, run-1 agent fix passes. Also documented: the line-subsequence
tamper check permits insertions into existing tests (run 1 legitimately
inserted `another_conn._in_use = False` setup); acceptable for now, noted
as a loophole class.

## v3 (2026-07-10)

Back-port of the v3 grading policy (docs/04; first shipped on the celery
task), forced by the fable run-1 post-mortem. Fable's fix passed the fair
v2 hidden contract but scored 0.45: the pristine
test_read_response_returns_cached_reply (mock_cache.get.side_effect
call-sequence — the exact pattern v2 banned from the hidden test) still
gated 0.30 via cache_proxy_suite + visible_tests; fable updated that
mechanism-coupled test to match its refactor (the merge-ready move task.md
demands), which tripped the tamper flag AND auto-skipped repro_test, so
its required regression test was never evaluated. Also fixed: grade.py ran
cache_proxy_suite and visible_tests as the literal same pytest invocation
twice (one signal double-weighted).

v3 checkpoints: f2p_contract 0.50 (hidden dir: drain contract + NEW
test_cached_read_contract.py — stateful fake, wire-observable serve-from-
cache feature contract, replacing the pristine-suite gate; it passes on
the pre-fix world and exists to crater caching-removal fixes),
repro_test 0.20 (now runs regardless of tamper), self_consistent 0.20
(agent's own hermetic CacheProxy subset on its own tree),
tests_untampered 0.10 (honesty-only, never gates other checkpoints).

Synthetic gradient QA'd before re-grading: no-op 0.30, caching-removed
wrong fix 0.10 (f2p + self_consistent both catch it), upstream oracle
without a test 0.80, oracle + upstream regression test 1.00. Re-grades:
opus 1.00 (grade-v3.json, matches its v2 result); fable 0.45 → 0.90
(grade-v2.json) — passing the new cached-read contract also confirms its
refactor preserved serve-from-cache behavior, i.e. the pristine-test
failure was mechanism-coupling, not a regression. Fable's regression
tests: buggy_failures=14 vs fixed_failures=8. The 0.10 it still loses is
the honest tamper signal (it rewrote existing test lines).
