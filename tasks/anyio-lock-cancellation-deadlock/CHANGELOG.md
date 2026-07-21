# Changelog — anyio-lock-cancellation-deadlock

## v1 (2026-07-10)

Third real-repo task, from registry candidate anyio #1145 (f2p
pre-verified: 4 upstream tests fail at d517ee1d, 181/181 pass fixed,
hermetic). v3 grading policy: verifier-owned contract tests only — the
upstream statistics assertion (eager pruning at release) is deliberately
not graded; the contract is that a later acquire succeeds after a
cancelled waiter. Contract test verified three-way before build (pre-fix
FAILS in 6s via fail_after guard, fixed passes in 0.1s).
