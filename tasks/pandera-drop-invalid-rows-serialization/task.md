# Loaded validation schemas silently stop dropping invalid rows

From: data-platform
Priority: high

We validate every incoming batch with pandera. Several of our schemas are
configured to *drop* rows that fail validation rather than fail the whole
batch — a handful of bad records shouldn't block an otherwise-good load — and
those validations run in lazy mode.

We recently moved our schema definitions out of the application code and into
versioned config: each schema is now serialized (we use both YAML and JSON in
different services), stored in our config repo, and loaded at runtime instead
of being constructed inline in Python. Since that change, the drop-bad-rows
behavior has silently stopped working.

Concretely, on a batch that contains a few invalid records:

- A schema **built inline in Python** validates fine — the bad rows are
  dropped and the good rows come back.
- The **same schema, loaded from its serialized config**, does not drop the
  bad rows. Depending on the service, the whole batch either errors out or the
  bad records pass straight through into downstream tables.

What we've been able to pin down:

- It reproduces with both our YAML services and our JSON services.
- It's specific to schemas we load from config. If we go back to constructing
  the schema inline, the drop behavior returns.
- Schemas that don't rely on dropping invalid rows behave the same whether
  they're loaded from config or built inline — those services are unaffected.

Please investigate and fix this so a schema loaded from its serialized form
behaves the same as the identical schema constructed in Python. Add a
regression test that fails on today's code and passes once the fix is in.

## General instructions

- You are expected to act autonomously as a software engineer; do not stop
  until the change is merge-ready.
- Dependencies are not pre-installed; manage them yourself. This project uses
  `setuptools_scm`, and this checkout has no git history, so an editable
  install needs `SETUPTOOLS_SCM_PRETEND_VERSION_FOR_PANDERA=0.31.2` set (e.g.
  `SETUPTOOLS_SCM_PRETEND_VERSION_FOR_PANDERA=0.31.2 pip install -e ".[pandas,io]"`).
  The pandas-backend tests run in-process with no external services.
- Not all tasks are solvable by reading source code alone.
