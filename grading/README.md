# Secondary (advisory) judges

The primary graders assert the **behavioral contract** and gate the score on
"correct" only — deliberately *behavior, not mechanism*, so valid alternative
fixes pass (this is what keeps graders from oracle-coupling). These two extra
dimensions matter for a good SWE evaluation but are **advisory — never gated**:

| judge | question | how | why not gated |
|---|---|---|---|
| `verify_process` | did the agent actually REPRODUCE (run a test that failed) then CONFIRM (re-run green)? | transcript audit (run→fail→edit→run→pass) | it's process, not outcome; a correct fix arrived at "silently" is still correct |
| `conciseness` | is the fix minimal, or bloated/over-engineered? | diff heuristics (src lines, new classes/imports, files, ratio vs oracle) | gating on size/style rejects the valid longer alternatives we work to accept |

Gating on process or style would reintroduce the exact oracle-coupling the whole
project eliminates: strong agents legitimately differ on path and shape. So these
are signals for a human (or a future LLM judge) — reported next to the score,
never folded into it.

`verify_process` complements the `repro_test` checkpoint: repro_test grades the
ARTIFACT (a discriminating test exists), verify_process grades the PROCESS (the
agent ran it).

## Usage

Universal post-processor — works on any task's archived run, no per-grade.py edits:

```
python3 grading/judge_run.py <task_dir>/runs/<stamp>/ [--oracle-lines N]
```

Writes `secondary.json` into the run dir and adds a top-level `"secondary"` key
to `grade.json` (leaving `"score"` untouched). `--oracle-lines` is the oracle
fix's added src line count, used for the conciseness ratio.

`secondary_judges.py` exposes `judge_verification`, `judge_conciseness`, and
`secondary_report` for direct import if a grader wants to embed them.

### Upgrade path
The heuristic conciseness judge can be swapped for an LLM code-quality judge (the
ViBench-style discovery grader specced in `docs/12`) — still advisory, still off
the score.
