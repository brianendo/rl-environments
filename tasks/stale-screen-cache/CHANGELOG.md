# Changelog — stale-screen-cache

## v1 (2026-07-10)

First runtime task in the SDUI gym (docs/08 T3 class). Grew out of a real
framework feature: mosaic's publish endpoint (mosaic commit 0cef8c0) with
the ETag-registry invalidation removed. The report is written so that
unconditional spot-checks look healthy — reproduction requires replaying a
cached client's conditional request across a publish. New checkpoint shape:
repro_test grades reproduction as an artifact (the agent's regression test
must fail on the pristine buggy world).

## Run-record post-mortem (2026-07-26)

`runs/20260710T012025Z-v1-fable/` scores 1.0 with every checkpoint true, but
its `diff.patch` contains only `.pyc` files — no source change at all. The
transcript shows 3 edits to `server/app.py` and `stale_fixed` is a behavioral
check that had to genuinely pass, so **the grading is sound and the archived
artifact is what broke.** The run is marked `RECORD_INVALID` and must not be
used for any diff-based analysis.

Root cause was never reproduced (the sandbox is long gone; all three runs
launched within one second of each other, so a race during the parallel loop
is the suspect). `run_agent.sh` now **detects** the condition rather than
claiming to prevent it: if the diff carries no non-bytecode change while the
transcript shows edit tool calls, the run is flagged at capture time.

Two real defects were fixed in the same pass, both found while investigating:

- **Bytecode polluted every baseline and diff.** `world/` trees carry
  `__pycache__` on disk; the repo-root `.gitignore` does not apply to the
  sandbox's fresh `git init`, so bytecode was committed into the baseline and
  then reappeared as a change once the agent ran the suite. Now excluded via
  `.git/info/exclude` — chosen over a `.gitignore` inside `world/` so the
  agent's view of the repo is unchanged.
- **Same-second runs of the same model silently overwrote each other.**
  `OUT_DIR` is keyed on a second-granularity timestamp plus model, and
  `mkdir -p` does not fail on an existing directory, so `./run_agent.sh opus 3`
  could lose records. Now suffixed `-2`, `-3`, … on collision.

### Archived diffs cleaned (2026-07-26)

The bytecode fix above stops the pollution going forward; it does not touch
records already written. 19 archived `diff.patch` files across six tasks were
cleaned in the same pass by removing whole `diff --git` sections whose path is
`__pycache__/` or `*.py[cod]`. 522 lines removed, zero added.

Kept sections are byte-identical — verified by asserting the split reassembles
to the original before writing, then checking `git diff` on the results
contains no added lines and no deletion outside a bytecode section. Some runs
were mostly noise: `partial-refund-cent-loss/20260709T221746Z-v4-opus` went
from 268 lines to 201, and 20 of its 25 sections were bytecode.

`stale-screen-cache/20260710T012025Z-v1-fable` was **deliberately skipped**.
Its diff is bytecode-only, and that is the evidence of the capture bug — the
originals of everything else remain in git history regardless.
