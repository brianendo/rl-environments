# Changelog — stale-screen-cache

## v1 (2026-07-10)

First runtime task in the SDUI gym (docs/08 T3 class). Grew out of a real
framework feature: mosaic's publish endpoint (mosaic commit 0cef8c0) with
the ETag-registry invalidation removed. The report is written so that
unconditional spot-checks look healthy — reproduction requires replaying a
cached client's conditional request across a publish. New checkpoint shape:
repro_test grades reproduction as an artifact (the agent's regression test
must fail on the pristine buggy world).
