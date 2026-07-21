# Task runs randomly missing from the database

From: platform-reliability
Priority: high

We're losing task runs. Flows complete successfully on our workers — the task
logs are right there in the worker output, the flow run shows COMPLETED — but
when we look the tasks up in the database (and the UI), the task-run rows for
some of those flows simply aren't there. This query finds them:

```sql
SELECT * FROM flow_run
WHERE state_type = 'COMPLETED'
  AND NOT EXISTS (SELECT 1 FROM task_run WHERE task_run.flow_run_id = flow_run.id);
```

What we've observed:

- It's **intermittent and looks random** — the same flow, run again, usually
  records fine. Affected flows ran to completion; the task runs really executed.
- It shows up under **load / long-running servers**. A freshly started server is
  fine for a while; the longer it's up and the more events flow through it, the
  more often we see gaps. Restarting the server temporarily "fixes" it.
- Once a server starts dropping task runs, it seems to keep dropping them until
  we restart it — as if something stops keeping up rather than a one-off blip.

We've confirmed the events for these task runs are emitted by the worker, so the
runs happen; they just never make it into the database. Please investigate and
fix it so task runs are reliably recorded even under sustained load, and add a
regression test that fails on today's code.

## General instructions

- You are expected to act autonomously as a software engineer; do not stop until
  the change is merge-ready.
- Dependencies are managed for you in this environment (`prefect` is installed
  editable; `pytest`, `pytest-asyncio` are available).
- Not all tasks are solvable by reading source code alone.
