# Tasks are executing twice — duplicated downstream data

From: platform-ops
Priority: critical

We run Airflow 3 with the Celery executor across two schedulers. A few
times a week — always in the same window as a scheduler pod getting
recycled — a task that was already running gets **run a second time**. The
duplicates are real work, not retries: our warehouse ends up with doubled
rows, and idempotent-unsafe jobs have paged us twice this month.

What we've pieced together from logs:

- The first execution never errors — it's healthy and mid-run when the
  duplicate is scheduled.
- The replacement scheduler's logs around those windows mention resetting
  orphaned tasks.
- We can't reproduce it on demand; it needs the scheduler to go down at
  just the wrong moment.
- It survived a broker restart and a clean redeploy — this isn't stale
  state on one host.

Please find the root cause and fix it — and **add a regression test to the
existing suite that reproduces the problem** (it should fail on today's
code). Guardrails: adoption of genuinely orphaned tasks must keep working,
and whatever you change must behave on PostgreSQL, MySQL, and SQLite —
we run all three across environments.

## General instructions

- You are expected to act autonomously as a software engineer; do not stop
  until the change is merge-ready.
- Dependencies are not pre-installed; manage them yourself (`uv sync` at
  the repo root sets up the workspace; unit tests run with
  `.venv/bin/python -m pytest <file>`; the relevant unit tests do not need
  a running broker or Postgres).
- Not all tasks are solvable by reading source code alone.
