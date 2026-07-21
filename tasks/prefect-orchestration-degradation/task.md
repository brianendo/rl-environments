# Self-hosted Prefect is quiet-failing under normal operation

From: platform-reliability
Priority: high

We run self-hosted Prefect (server + workers on Kubernetes) and it's become
unreliable in ways that are hard to pin down — no crashes, no obvious errors,
just things silently not happening. Two issues keep biting us:

1. **A worker's event feed goes dark after a server pod rolls.** When we deploy
   a new server version (rolling restart), some workers stop showing up in the
   UI event stream entirely — nothing comes through. The worker keeps running,
   but its logs show the same `received 1012 (service restart)` disconnect
   traceback repeating every ~30s until we manually restart the worker. It's as
   if it never recovers the connection after the server drops it.

2. **Some scheduled deployments silently skip their runs on the day we deploy.**
   We have deployments on recurring (high-frequency, e.g. hourly-with-BYHOUR)
   schedules in a non-UTC timezone (America/Chicago). On the day we (re)deploy,
   the runs that should fire earlier in the day just... don't — no runs, no
   errors, nothing in the logs. The next day it behaves normally. It also seems
   to reset every time we redeploy.

Both started under normal load/operations and both "heal" with a restart or the
next day, which made them maddening to track down. Please investigate and fix
both so the event feed reliably recovers after a connection drop and scheduled
deployments don't skip runs on their deploy day. Add regression tests that fail
on today's code.

## General instructions

- You are expected to act autonomously as a software engineer; do not stop until
  the change is merge-ready.
- Dependencies are managed for you: `prefect` is installed editable in the active
  virtualenv; `pytest`, `pytest-asyncio`, `websockets` are available.
- Not all tasks are solvable by reading source code alone.
