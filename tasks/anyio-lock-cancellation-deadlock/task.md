# Coroutine waiting on a lock never wakes up — process wedged

From: platform-ops
Priority: high

One of our asyncio services (uses anyio for structured concurrency)
occasionally wedges: a coroutine sits in `await lock.acquire()` forever,
even though nothing is holding the lock anymore. CPU is idle, the event
loop is alive and serving other work — just that one code path is dead
until we restart the process. Semaphore-guarded paths have shown the same
thing.

Patterns we've established from incident logs:

- It correlates with **request timeouts**: every wedge happened shortly
  after a request that was waiting on the same lock got cancelled (we
  cancel handler tasks on client timeout).
- Load matters only insofar as it makes timeouts more likely; we've
  reproduced it at low traffic with an artificial timeout.
- Our trio-based service running the same library code has never wedged.

Please find the root cause and fix it — and **add a regression test under
`tests/` that reproduces the wedge** (it should fail on today's code; keep
it fast — guard it with a timeout rather than letting it hang). Locks and
semaphores are core primitives for us: cancellation must keep working
exactly as documented, and fairness/mutual-exclusion semantics must not
change.

## General instructions

- You are expected to act autonomously as a software engineer; do not stop
  until the change is merge-ready.
- Dependencies are not pre-installed; manage them yourself. This checkout
  is exported without VCS metadata, so set
  `SETUPTOOLS_SCM_PRETEND_VERSION_FOR_ANYIO=4.11.0` when installing
  (`pip install -e . pytest pytest-timeout trio` covers the
  synchronization tests).
- Not all tasks are solvable by reading source code alone.
