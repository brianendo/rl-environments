# rl-environments — working instructions

Agent-evaluation environments. Start by reading **`ARCHITECTURE.md`** (how the
whole repo works). Design record is in `docs/` (numbered).

## Keep ARCHITECTURE.md current

**When you make a major change, update `ARCHITECTURE.md` in the same commit.**
Major = anything that changes how the system works or is used, e.g.:
- adding/removing a task lane, the harness, or the skill
- changing the task anatomy, the run lifecycle, or the grading contract
- changing the isolation/anti-leak scheme or its enforcement
- a finding that changes the difficulty theory (currently: cause-layer
  displacement)

Not major (skip it): a single new task built on the existing pattern, a
calibration run, a doc/CHANGELOG note. When unsure, update the one-line
"Last substantive update" date and the relevant section.

## Keep README.md and FINDINGS.md current

The repo is public — README.md is the front page
and FINDINGS.md is the lessons rollup. When your change affects either, update
it in the same commit:
- README: a new lane, a change to task anatomy or the run/grade commands, a
  new example task worth listing, or a change to the house rules.
- FINDINGS: a newly *validated* lesson (difficulty lever, grader failure
  mode, anti-leak or environment trap) — validated means confirmed by a run
  or a QA gate, not hypothesized. Link the doc/CHANGELOG where the full
  record lives.
Keep personal/strategy material out of the repo.

## Building a real-repo task

Use the `creating-real-repo-tasks` skill — it is the pipeline (harvest →
fail2pass gate → scrubbed world → symptoms-only ticket → shape-agnostic
hidden grader → second-valid-fix QA → calibrate). Do not skip its steps; its
"common mistakes" table is every error already paid for.

## Calibration model rule

Fable is the only valid frontier-calibration probe (strongest available; opus
is a tier below — an opus failure is confounded by tier). Use opus/cheaper for
ALL build work (harvest, grader construction, fail2pass, conversation). Spend
fable runs only to measure the frontier.

## Non-negotiables

- Never grade against a world that kept git history (`rm -rf .git`; 4 guard
  points enforce it). Agents actively `git show` old commits to find the fix.
- Hidden tests assert the behavioral contract, never the oracle's mechanism.
- Audit every agent transcript for oracle-hunting before trusting a score.
- Worlds are gitignored and rebuilt from pinned commits — never vendor them.
