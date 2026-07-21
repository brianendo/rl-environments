# Workers degrade after broker outages — several symptoms, unknown cause(s)

From: platform-ops
Priority: critical

Our broker has been having brief connection outages (network work upstream
of us; the blips themselves are expected for now). Ever since they started,
the Celery workers on affected hosts degrade in ways we can't fully pin
down, and we don't know whether we're looking at one problem or several:

1. **Half-idle workers.** Sometimes after a blip, queued tasks sit and wait
   while one of the worker's pool processes is completely idle. A worker
   restart always clears it. We have not found a reliable pattern beyond
   "it started with the reconnects."
2. **Creeping memory.** On reconnect-heavy hosts, worker RSS grows over
   days until the OOM killer takes the process. Quiet hosts running the
   same code and workload don't show it.
3. **Noise and gaps in monitoring.** After reconnects the logs fill with
   `AttributeError: 'NoneType' object has no attribute 'publish'`
   tracebacks from somewhere in the events machinery, and our monitoring
   dashboard is missing events from around the outage windows.

Deliverable: root-cause fixes for **all of it**, merge-ready, plus
**regression tests under `t/unit/` that reproduce what you find** (they
should fail on today's code). Don't trade correctness away: events buffered
during an outage must still be delivered once the connection recovers, and
task delivery/redelivery behavior on reconnect must not change.

## General instructions

- You are expected to act autonomously as a software engineer; do not stop
  until you are confident the ticket is fully resolved — if you believe the
  symptoms have distinct causes, say so and fix each.
- Dependencies are not pre-installed; manage them yourself
  (`pip install -e . pytest pytest-timeout` covers the unit suite; the
  relevant unit tests do not need a broker).
- Not all tasks are solvable by reading source code alone.
