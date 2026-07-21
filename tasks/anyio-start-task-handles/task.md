# Task handles for `start_soon()` and `start()`

From: maintainer
Type: feature, release-committed

Since task handles landed for `TaskGroup.create_task()` in 4.14, the issue
tracker keeps collecting the same request from integrators: they spawn with
`start_soon()`/`start()` (function + args, the classic API) and then have no
way to await an individual task's result, cancel just that task, or find out
how it ended — short of wiring a memory stream or a wrapper around every
task function. The group consensus is to extend handle support to both
spawning methods. This ships in the next minor release.

The contract:

- `TaskGroup.start_soon(func, *args)` returns the new task's handle (it
  currently returns `None`). Everything a handle already does applies:
  awaiting it yields the task function's return value, `wait()`,
  `cancel()`, `exception`, `status`.
- `TaskGroup.start(func, *args)` grows a keyword-only flag,
  `return_handle` (default `False`). The default MUST behave exactly as
  today — callers get the value passed to `task_status.started(...)`; this
  is a hard backwards-compatibility requirement. With
  `return_handle=True`, callers get the task's handle instead, and the
  started value must be available on it as `handle.start_value`
  (`None` if `started()` was called with no value).
- `start()` must also accept a *synchronous* callable that signals
  readiness by calling `task_status.started(...)` before returning the
  coroutine to run — the wrapper pattern our thread-bridging users need.
  Works with and without `return_handle`. Calling `started()` twice on the
  same task status must raise `RuntimeError` (surfaced by `start()`, not
  swallowed into the group).
- Error behavior must be identical on both backends, for both spawning
  methods: handing either method a callable whose return value is not a
  coroutine raises `TypeError` with a message that names the callable and
  states that its return value **is not a coroutine object**. (Today the
  trio path instead says the function "appears to be synchronous" — that
  inconsistency is part of what this feature cleans up.) Spawning on an
  inactive/closed group keeps raising `RuntimeError` as it does today.
- Backend parity throughout: asyncio (incl. uvloop and eager task
  factories) and trio must behave the same. A failing task must still
  deliver its exception to the task group exactly as it does today.

Add tests that fail on the current code. Existing behavior must not
regress — `python -m pytest tests/test_taskgroups.py tests/test_from_thread.py`
is the affected surface; if a handle-based implementation legitimately
changes the *shape* of an existing test's expected exception structure,
update that test with a comment saying why (we did the same when
`create_task()` landed).

Environment notes: work in a venv on Python 3.13. Install the project with
`pip install -e ".[trio]" --group test` (the test dependencies are a PEP 735
dependency group; recent pip or uv understands `--group`). This tree has no
git metadata, so setuptools-scm cannot derive a version — export
`SETUPTOOLS_SCM_PRETEND_VERSION_FOR_ANYIO=4.13.0` before installing.

Deliverable is a merge-ready change. Act autonomously; manage dependencies
yourself.
