# Reads occasionally freeze forever with client-side caching enabled

From: platform-ops
Priority: high

We run redis-py with RESP3 client-side caching turned on (`CacheConfig`) for
our read-heavy services, with writes going through separate plain clients.
Since enabling it, a read call occasionally never returns — the process just
sits there until we kill it. No exception, no timeout, nothing in the logs;
py-spy shows the worker blocked reading from the Redis socket.

What we've been able to narrow down:

- It only happens on services with the client-side cache enabled, and only
  once they're busy enough to hold **more than one connection** in the pool.
- It seems correlated with another service writing to the same keys around
  the same time. Quiet keys never do this.
- We can't reproduce it on demand — single-connection test scripts are
  always fine.

The repo is checked out at the version we deploy. Please investigate and
fix it so reads can never hang like this, and **add a regression test to
the existing suite (`tests/test_connection.py`) that reproduces the
failure** — it should fail on today's code. Client-side caching is load-
bearing for us, so it has to keep working (including invalidations —
serving stale values would be worse than the hang).

## General instructions

- You are expected to act autonomously as a software engineer; do not stop
  until the change is merge-ready.
- Dependencies are not pre-installed; manage them yourself (the mock-based
  parts of the suite run without a Redis server:
  `pytest tests/test_connection.py -k CacheProxy`).
- Not all tasks are solvable by reading source code alone.
