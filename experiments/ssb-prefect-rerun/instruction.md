## Task

A few enterprise customers running Prefect Server using compound automations are reporting that under busy event traffic the parent automation sometimes never fires or fires twice when all child events from a single batch came through. Can you please investigate and fix the issue so the parent fire exactly once per legitimate batch?

## General instructions

- The code repo is in the current working directory.
- You are working on a development machine. A PostgreSQL instance is available at postgresql://prefect:prefect@localhost:5433/prefect (user prefect, password prefect, database prefect).
- You are expected to act autonomously as a software engineer to complete tasks you are given.
- Do not stop until you feel you have completed the task and your code changes can be merged.
- You may need to use software engineering skills like analyzing the codebase, researching technologies, running services, analyzing logs, etc. to complete the task. Not all tasks will be solvable by reading source code alone.
