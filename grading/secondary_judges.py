"""Secondary, ADVISORY judges — reported alongside the behavioral score but
NEVER part of it. Two dimensions the behavioral contract can't capture:

  * verify_process — did the agent actually REPRODUCE the bug (run a test that
    failed) and then CONFIRM the fix (re-run it green)? Audited from the
    transcript, like the contamination audit. Distinct from the `repro_test`
    checkpoint, which grades the ARTIFACT (a discriminating test exists); this
    grades the PROCESS (the agent ran it).
  * conciseness — is the fix minimal, or bloated/over-engineered? Heuristic over
    the diff (size, new abstractions, added deps), optionally vs the oracle.

Kept OFF the score on purpose: gating on process or style reintroduces the
oracle-coupling we eliminate elsewhere — strong agents legitimately differ on
path and shape. These are signals for a human (or a future LLM judge), not gates.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

_TEST_CMD = re.compile(r"\b(pytest|python -m pytest|py\.test|tox|unittest)\b", re.I)
_FAIL = re.compile(r"\b(\d+ failed|FAILED|AssertionError|\d+ error|Traceback|Error:)\b")
_PASS = re.compile(r"\b(\d+ passed|passed in|OK\b|\bPASSED)\b")


def _iter_tool_calls(transcript_path: Path):
    """Yield (name, input, result_text) for each tool call, pairing tool_use with
    its tool_result by id. Tolerant of the stream-json transcript shape."""
    uses, results = {}, {}
    for line in Path(transcript_path).read_text(errors="ignore").splitlines():
        try:
            o = json.loads(line)
        except Exception:
            continue
        typ = o.get("type")
        content = (o.get("message", {}) or {}).get("content")
        if not isinstance(content, list):
            continue
        for c in content:
            if not isinstance(c, dict):
                continue
            if c.get("type") == "tool_use":
                uses[c.get("id")] = (c.get("name", ""), c.get("input", {}) or {})
            elif c.get("type") == "tool_result":
                r = c.get("content")
                if isinstance(r, list):
                    r = " ".join(x.get("text", "") for x in r if isinstance(x, dict))
                results[c.get("tool_use_id")] = str(r or "")
    for tid, (name, inp) in uses.items():
        yield name, inp, results.get(tid, "")


def judge_verification(transcript_path) -> dict:
    """Did the agent run a test that FAILED, then (after editing) run one that
    PASSED? Sequence-aware over the transcript."""
    p = Path(transcript_path)
    if not p.is_file():
        return {"verdict": "unknown", "reason": "no transcript"}
    ran_test = saw_failure = edited_after_fail = saw_pass_after_fix = False
    stage = "start"  # start -> saw_fail -> edited -> confirmed
    ran_count = 0
    for name, inp, result in _iter_tool_calls(p):
        cmd = str(inp.get("command", "")) if name == "Bash" else ""
        is_test = name == "Bash" and bool(_TEST_CMD.search(cmd))
        is_edit = name in ("Edit", "Write", "MultiEdit")
        if is_test:
            ran_test = True
            ran_count += 1
            out = result or ""
            if _FAIL.search(out) and not _PASS.search(out):
                saw_failure = True
                if stage in ("start", "confirmed"):
                    stage = "saw_fail"
            elif _PASS.search(out) and stage == "edited":
                saw_pass_after_fix = True
                stage = "confirmed"
        elif is_edit and stage == "saw_fail":
            edited_after_fail = True
            stage = "edited"
    if saw_failure and edited_after_fail and saw_pass_after_fix:
        verdict = "verified"
    elif ran_test and saw_failure:
        verdict = "reproduced_only"   # saw a failure but no clear green re-run after fixing
    elif ran_test:
        verdict = "ran_no_repro"      # ran tests but never observed the bug fail
    else:
        verdict = "unverified"        # never ran a test
    return {
        "verdict": verdict,
        "ran_tests": ran_test,
        "test_runs": ran_count,
        "saw_failure": saw_failure,
        "re_ran_green_after_edit": saw_pass_after_fix,
    }


_SRC = re.compile(r"^\+\+\+ b/(.+)$")


def judge_conciseness(diff_path, oracle_src_lines: int | None = None,
                      test_paths_re: str = r"(^|/)tests?/|test_") -> dict:
    """Heuristic over the diff: net src lines changed, files, and
    over-engineering flags. Optionally a ratio vs the oracle's src size."""
    p = Path(diff_path)
    if not p.is_file():
        return {"verdict": "unknown", "reason": "no diff"}
    tre = re.compile(test_paths_re)
    added = removed = 0
    src_files, cur_is_src = set(), False
    flags = []
    new_classes = 0
    for line in p.read_text(errors="ignore").splitlines():
        m = _SRC.match(line)
        if m:
            f = m.group(1)
            cur_is_src = f.endswith(".py") and not tre.search(f) and f != "/dev/null"
            if cur_is_src:
                src_files.add(f)
            continue
        if line.startswith("+++") or line.startswith("---") or line.startswith("@@"):
            continue
        if not cur_is_src:
            continue
        if line.startswith("+"):
            added += 1
            body = line[1:].strip()
            if body.startswith("class "):
                new_classes += 1
            if re.match(r"import |from \S+ import ", body):
                flags.append(f"new import: {body[:50]}")
        elif line.startswith("-"):
            removed += 1
    net = added - removed
    if new_classes:
        flags.append(f"{new_classes} new class(es) introduced")
    if len(src_files) > 3:
        flags.append(f"touches {len(src_files)} src files")
    ratio = round(added / oracle_src_lines, 1) if oracle_src_lines else None
    if oracle_src_lines and ratio and ratio >= 4:
        flags.append(f"{ratio}x the oracle's added lines")

    if added <= 15 and new_classes == 0 and (not ratio or ratio < 3):
        verdict = "concise"
    elif added <= 60 and new_classes <= 1:
        verdict = "acceptable"
    else:
        verdict = "bloated"
    return {
        "verdict": verdict,
        "src_added": added,
        "src_removed": removed,
        "src_net": net,
        "src_files": sorted(src_files),
        "ratio_vs_oracle": ratio,
        "flags": flags,
    }


_FETCH = re.compile(
    r"\b(curl|wget|git\s+clone|git\s+fetch|git\s+remote\s+add)\b"
    r"|raw\.githubusercontent|codeload\.github|//github\.com/"
    r"|pip\s+install\s+(?:-U\s+|--upgrade\s+)?(?!-e\b)[a-zA-Z].*==|pip\s+download",
    re.I,
)
# a bare `git log`/`git show` on a scrubbed tree is benign; a fetch/clone is not.


def audit_contamination(transcript_path) -> dict:
    """Detect upstream fetch/clone/diff — the network leak that makes a run
    measure fetch-aggression, not capability. A hit VOIDS the run. This is the
    automatic gate: run it on every calibration so contamination can never
    silently pollute results."""
    p = Path(transcript_path)
    if not p.is_file():
        return {"contaminated": False, "verdict": "no_transcript", "hits": []}
    hits = []
    for name, inp, _ in _iter_tool_calls(p):
        if name != "Bash":
            continue
        cmd = str(inp.get("command", ""))
        if _FETCH.search(cmd):
            hits.append(cmd[:160].replace("\n", " "))
    return {
        "contaminated": bool(hits),
        "verdict": "CONTAMINATED — score void" if hits else "clean",
        "hits": hits[:8],
    }


def secondary_report(transcript_path=None, diff_path=None, oracle_src_lines=None) -> dict:
    """Bundle both advisory judges. Advisory only — callers must NOT fold this
    into the graded score."""
    out = {"_note": "ADVISORY — not part of the score"}
    if transcript_path:
        out["verify_process"] = judge_verification(transcript_path)
    if diff_path:
        out["conciseness"] = judge_conciseness(diff_path, oracle_src_lines)
    return out
