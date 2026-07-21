# Discovery-based grader as an oracle-coupling detector (SDUI lane)

*Spec, 2026-07-12. Motivated by ViBench's discovery-based eval agent (docs/05,
docs/10). Turns our 3x-recurring oracle-coupling wound from a **reactive**
catch (post-hoc, per docs/09) into an **automatic QA-time alarm**. Status:
specced, not built.*

## The problem this solves

Our hidden graders assert the behavioral contract, but the *implementation* of
that assertion keeps leaking the oracle's mechanism. Recurred 3x in the
real-repo lane (redis v1, celery-worker v1 fixture, airflow v1) — each time a
strong agent shipped a *valid alternative* fix and the mechanism-coupled test
wrongly scored it low. The current guard (skill step 7: "hand-author a second
valid fix, it must also score 1.00") works but is **manual, single-shot, and
only catches false negatives**. It relies on a human both inventing a
sufficiently-different second fix and eyeballing the result.

The SDUI grader (`harness/mosaic_harness/task_grading.py`) has the same latent
risk in two checkpoints:
- `visual_structure` — present-checks against `hidden/expected.json` assert a
  specific node structure. A valid alternative screen JSON that renders
  identically but composes nodes differently can fail these.
- `data_binding` — `hidden/expected_texts.json` text checks. Position-free
  today, but still an enumerated oracle list; a correct render that words a
  value differently, or a *contract hole* the list simply doesn't cover, is
  invisible to it.

## The core idea: a second, independent behavioral oracle

Add a **discovery-based grader** modeled on ViBench: a vision-capable eval
agent that is given the *rendered output* + a *natural-language behavioral
contract*, and must judge whether the render satisfies the contract — while
being **structurally unable to see the oracle**. It never reads
`expected.json`, `expected_texts.json`, or the oracle screen JSON. It reasons
from pixels (and, optionally, the extracted DOM node tree) against an NL
statement of intent it cannot pattern-match to a reference shape.

It **never changes the score.** The crisp checkpoint grader stays authoritative
for difficulty measurement (that is our differentiator — tunable, contract-
coupled difficulty; an LLM judge is too noisy to measure a lever with). The
discovery grader is a QA instrument that runs on the *fixture gradient* and
raises alarms when the two graders disagree.

## The heart: the disagreement matrix

Run both graders on each QA fixture (oracle, second-valid-fix, noop, hardcode,
fail-soft-blank). Reduce each to PASS/FAIL at the checkpoint under test. Four
cells:

| crisp | discovery | interpretation | action |
|---|---|---|---|
| PASS | PASS | agree — genuine solve | none |
| FAIL | FAIL | agree — genuine miss | none |
| **FAIL** | **PASS** | **oracle-coupling alarm** — crisp grader rejected a render the behavioral judge accepts. The checkpoint is mechanism-coupled (valid alternative node arrangement / reworded value). | **rewrite the checkpoint shape-agnostic before spending a calibration run** |
| **PASS** | **FAIL** | **contract-hole alarm** — crisp grader accepted a render that violates the contract. The checkpoint set is *incomplete*: a required behavior isn't asserted. This is the phantom-field failure mode (a blank-bound field the structure checks didn't catch). | **add the missing checkpoint** |

Both off-diagonal cells are wins. The contract-hole cell (PASS/FAIL) is the one
the manual second-valid-fix gate **cannot** catch — it only ever looked for
false negatives. This is why the detector is *bidirectional* and worth more
than the guard it augments.

The expected signature on a healthy task: agreement on every fixture, and
specifically FAIL/FAIL agreement on `fail-soft-blank` at the phantom checkpoint
(both graders reject the blank). If the discovery grader passes the blank, the
*contract text* is too weak — fix the contract, not the grader.

## Inputs / outputs contract (the anti-leak boundary)

The discovery grader **may** see:
- the rendered screenshot (`render_and_extract` already produces one for SSIM),
- optionally the extracted node tree (`extraction["nodes"]`) as a compact dump —
  useful for asserting text presence without OCR flakiness,
- `hidden/contract.md` — the NL behavioral contract (new artifact, below),
- the task's public mock image (what the agent saw), when the contract references it.

The discovery grader **must never** see:
- `hidden/expected.json`, `hidden/expected_texts.json`, `hidden/grade_config.json`,
- the oracle screen JSON or `task.toml`,
- the crisp grader's checkpoint scores (judge blind, compare after).

Output — structured, one verdict per contract clause:
```json
{ "clauses": [ { "id": "carrier-name", "verdict": "pass|fail",
                 "evidence": "renders 'FedEx' in the shipping row" } ],
  "overall": "pass|fail" }
```
Forced JSON (schema-validated); the judge model retries on malformed output.

## New artifact: `hidden/contract.md`

A behavioral, mechanism-free statement of intent — the shape-agnostic source of
truth the discovery grader reasons against. Authored once per task. Example
clause for a phantom-field task:

> The shipping row shows a carrier name. The backend order payload does **not**
> contain a carrier field. A correct screen therefore displays a fixed carrier
> label; it must **not** show a blank, a placeholder, or a fabricated value
> pulled from an invented field. Under the alternate order payload the carrier
> label is unchanged (it is not data-bound).

Note this states the *contract* (including the phantom judgment) without stating
the *mechanism* (which node, which JSON key). That is exactly the property the
crisp `expected.json` cannot have.

## Interfaces to build

```
harness/mosaic_harness/discovery_grader.py
    judge(screenshot: Path, nodes: list|None, contract: str,
          *, model: str = "opus-or-cheaper", trials: int = 3) -> dict
        # builds a vision prompt (contract + screenshot [+ node dump]),
        # shells out to `claude -p` (mirror run_agent.sh's invocation) or SDK,
        # forces the JSON verdict schema, runs `trials` times, returns the
        # majority verdict per clause + a per-clause agreement rate.

harness/mosaic_harness/oracle_coupling_check.py   # the QA gate
    check(task_dir: Path, fixtures: dict[str, Path]) -> int
        # fixtures: {"oracle": path, "second_valid": path, "noop": path,
        #            "hardcode": path, "blank": path}
        # for each fixture: run grade_world() (crisp) AND judge() (discovery),
        # reduce both to PASS/FAIL at the checkpoint under test, print the 2x2
        # matrix, and EXIT NON-ZERO if any oracle-coupling or contract-hole
        # alarm fires. This is the automated replacement for the manual
        # second-valid-fix eyeball.
```

`grade_world()` is reused unchanged for the crisp side. The discovery side only
needs the screenshot `verify()` already writes (`screenshot_path`) and the
`nodes` `render_and_extract()` already returns — no new rendering.

## Variance handling (the infra-noise number)

An LLM judge is noisy; that noise is the enemy of difficulty control, so we
measure and bound it rather than trust it:
- Run `trials = 3` per fixture, take the majority per clause, and **report the
  disagreement rate** as this task's grader-noise figure (ties directly to the
  Replit reference *"Quantifying infrastructure noise in agentic coding evals"*,
  docs/05).
- A clause whose 3 trials don't agree is itself a signal: the *contract text* is
  ambiguous. Tighten the contract until the judge is self-consistent before
  trusting any alarm from that clause.
- Alarms only count when the discovery verdict is unanimous across trials. A
  split verdict is a "fix the contract" flag, not an oracle-coupling verdict.

## Where it runs

1. **Primary use — QA-time gate (skill step 7).** `oracle_coupling_check.py`
   runs on the fixture gradient *before any calibration run is spent*. It is the
   automated, bidirectional successor to "second valid fix must score 1.00."
   Green matrix → proceed to calibration; any alarm → fix grader/contract first.
2. **Optional — live-run cross-check (non-scoring).** On a real agent run, run
   the discovery grader on the agent's render and log a flag when it disagrees
   with the crisp score. Never touches the reported score; surfaces
   oracle-coupling that only a novel agent solution exposed (the exact way all
   3 historical cases were found — but now automatically).

## Scope: SDUI first, real-repo deferred

SDUI is the right first home: the behavioral surface is *pixels*, which a
vision judge reads natively, and the harness already renders + screenshots.
Real-repo is a much harder discovery problem — the "render" is test execution
and the judge would need to run the world and read a diff (closer to ViBench's
full notebook loop). Defer it; if the SDUI detector proves out, the real-repo
version is: give the judge the failing symptom + the agent's diff + a sandbox,
let it assert the behavioral contract by running the world. Out of scope here.

## Validation plan (how we prove the detector itself works)

The detector is only trustworthy if it *fires on a real coupling and stays
silent on a clean grader*. Two synthetic checks, both cheap:
1. **Must fire:** take a known-good task, deliberately re-couple one checkpoint
   (e.g. make `visual_structure` assert a specific node id the oracle happens to
   use), author a `second_valid` fixture that renders identically with a
   different node id. The matrix must raise an oracle-coupling alarm on that
   fixture. If it doesn't, the contract is under-specified.
2. **Must stay silent:** run the full clean gradient on an already-calibrated
   task (e.g. an SDUI generator L2 task: oracle 1.00 / blank gates). Every cell
   must be on-diagonal. Any spurious alarm = judge noise or ambiguous contract;
   tighten before use.

Both run with an opus-or-cheaper judge — this is BUILD work, not frontier
calibration, so the model-use rule keeps fable out of it.

## Cost & model

One vision judge call × `trials` × fixtures (~5) per task = ~15 cheap calls per
QA pass. Judge model = opus or cheaper (build work). Fable is never spent here.

## Non-goals

- **Not** a replacement for the crisp grader or a contributor to the score. The
  crisp contract-coupled checkpoints remain the sole authority for difficulty
  measurement.
- **Not** a real-repo tool (yet).
- **Not** a way to *lower* the grader-authoring bar — it *raises* it: it forces
  a clean, mechanism-free `contract.md` to exist for every task, which is itself
  a good discipline (it's the shape-agnostic spec the crisp checkpoints should
  have been derived from).

## Skill integration

Amend `creating-real-repo-tasks` step 7 (and the SDUI equivalent): the
"second valid fix must score 1.00" line becomes "run `oracle_coupling_check.py`
on the fixture gradient; the 2x2 matrix must be fully on-diagonal (no
oracle-coupling, no contract-hole alarms) before spending a calibration run."
Author `hidden/contract.md` as a required task artifact.

## Open questions

- **Node-dump vs pure vision.** Giving the judge the extracted node tree makes
  text-presence checks robust but reintroduces a (weaker) structural surface it
  could over-anchor on. Start pure-vision + mock reference; add the node dump
  only if OCR-style text reads prove flaky.
- **Contract authoring drift.** The contract is now a second source of truth
  next to `expected.json`. They can disagree by author error. Mitigation: the
  validation plan's "must stay silent" run *is* the consistency check — a
  spurious alarm on the clean gradient means contract and checkpoints disagree,
  which is exactly what we want surfaced.
```
