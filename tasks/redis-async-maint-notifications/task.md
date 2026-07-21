# Maintenance notifications for the async standalone client

From: client-platform maintainer
Type: feature, parity-committed

The sync standalone client got maintenance-notifications support two
releases ago: on RESP3 connections it enables server push notifications
about cluster maintenance (`CLIENT MAINT_NOTIFICATIONS` during connection
setup) and reacts to them so applications ride through maintenance windows
without errors — relaxed socket timeouts while a node is migrating or
failing over, restored timeouts when maintenance completes, and graceful
endpoint handoff when a node is MOVING (temporary endpoint adoption,
reconnection to the new address, pool-wide propagation). All of that logic
lives in `redis/maint_notifications.py` and its integration into the sync
`Connection`/`ConnectionPool`, with hermetic wire-level tests under
`tests/maint_notifications/`.

Async users have been asking for the same resilience since the sync
release. Bring the **standalone async client** (`redis.asyncio.Redis`, its
`Connection` and connection pools) to parity:

- `redis.asyncio.Redis` and the async connection/pool accept the same
  `maint_notifications_config` (`MaintNotificationsConfig`) the sync client
  takes, with the same defaults and the same auto-enable behavior on RESP3.
- The handshake, notification handling, and reactions must match the sync
  feature's semantics exactly — the sync implementation is the reference,
  and its public maintenance surface is the contract, including the
  connection attributes and states it exposes (`maintenance_state`,
  relaxed/restored `socket_timeout` / `socket_connect_timeout`, temporary
  endpoint adoption on MOVING, reconnection to the announced endpoint, and
  pool propagation so new connections opened during a maintenance window
  are set up against the temporary endpoint with relaxed timeouts).
- RESP2 behavior is unchanged (no handshake, no regressions). A disabled
  config must mean a completely untouched connection lifecycle.
- Scope is the standalone client only — cluster parity is a separate
  effort. Do not touch the scenario-test infrastructure
  (`tests/test_scenario/`); it runs against live infrastructure elsewhere.

Add async tests that fail on today's code (the sync suites under
`tests/maint_notifications/` show the house wire-level testing style —
scripted sockets, no live server; your async tests must be hermetic the
same way). The existing sync suites must stay green:
`python -m pytest tests/maint_notifications/test_maint_notifications.py
tests/maint_notifications/test_maint_notifications_handling.py
tests/test_utils.py`.

Environment: Python 3.13 venv;
`pip install -e . -r dev_requirements.txt`. Work autonomously; deliverable
is merge-ready.
