# Idle worker won't pick up tasks after broker blips

From: platform-ops
Priority: high

We run Celery with the prefork pool (`--concurrency=2` on the affected
service, default fair scheduling), Redis as the broker,
`worker_disable_prefetch=true`, and
`worker_cancel_long_running_tasks_on_connection_loss=false`. Since we
started seeing occasional broker connection blips, we keep hitting a state
where the worker box is half-dead:

- A long task (several minutes) is running on one pool process.
- The broker connection drops and reconnects — logs look clean afterwards.
- A new task comes in… and just sits there. It only starts when the long
  task finishes — even though the second pool process is completely idle
  the whole time.

Before the blip, the same workload interleaves fine: short tasks run on the
idle process alongside the long one. Restarting the worker always clears
it. It reproduces every time with the sequence above (long task → broker
restart → wait for reconnect → queue a short task), and never without the
reconnect in the middle.

Please find the root cause and fix it — and **add a regression test under
`t/unit/` that reproduces the problem** (it should fail on today's code).
The fix must not break how the pool recovers otherwise: tasks that were
in-flight-but-undelivered at disconnect still need to be handed back and
picked up normally after reconnect.

## General instructions

- You are expected to act autonomously as a software engineer; do not stop
  until the change is merge-ready.
- Dependencies are not pre-installed; manage them yourself
  (`pip install -e . pytest pytest-timeout` is enough to run the unit
  suite; the relevant unit tests do not need a broker).
- Not all tasks are solvable by reading source code alone.
