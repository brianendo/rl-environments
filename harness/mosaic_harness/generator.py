"""SDUI task GENERATOR — emit a difficulty-graded FAMILY of visual-fidelity
tasks from ONE base screen + world, by controlling how each displayed value
maps to the API payload.

Why this is the right knob. The corpus trace analysis (docs/09, docs/trace-
analysis/) shows the one axis that spans easy->frontier is *displacement*: the
distance between the vocabulary of the symptom and the location of the fix —
NOT surface size, cause count, or runtime class. The SDUI analog is the
distance between what the mock SHOWS and what the API SERVES:

    derivable  value comes straight from the payload             L0  (control)
    bind       value is entity-specific; grade payload differs   L1  (bind-vs-hardcode)
    phantom    value shown in the mock, ABSENT from the API      L2  (withheld judgment)
    quiet      value needs a transform of a bound field          L3  (two-sided, grep-proof)

L0 is API-derivable and solved by every tier (cf. featured-products 2/2).
L1 is the calibrated bind-vs-hardcode trap. L2 is the phantom-field trap that
went 0-for-5 vs the frontier — the SDUI equivalent of maximal displacement:
the value is on screen but has no source, so the model must withhold judgment
(bind-and-leave-absent) instead of fabricating. L3 layers a GREP-PROOF implied
requirement (a formatted/derived value) on top — the lever that survives what
displacement doesn't (docs/09, greppable-token refinement).

Each emitted task ships exactly what a hand-built T1 task does — mock.png,
expected.json, expected_texts.json, grade_config.json, ground_truth.json — plus
a difficulty_manifest.json, and is graded by the shared
`task_grading.grade_world`. So the generator is a *thin difficulty controller*
over the existing, calibrated factory + grader; it invents no new grading path.

CLI:
    python -m mosaic_harness.generator \\
        --base-screen tasks/product-spotlight-fidelity/hidden/ground_truth.json \\
        --world tasks/product-spotlight-fidelity/world \\
        --entity-param product_id --entity-a CARAFE-STD --entity-b TRAY-WALNUT \\
        --levels L0,L1,L2 --out-root /tmp/generated-family
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

from mosaic_harness import authoring
from mosaic_harness.reference_render import resolve_source


# --- difficulty levels: declarative, each maps a base screen to (screen,
# --- params, grade_params, grade_data, manifest) ---------------------------

LEVELS = ("L0", "L1", "L2", "L3")

LEVEL_DOC = {
    "L0": "derivable control — phantom rows removed; every value is API-backed "
          "and graded under a different entity (binding exercised, passes). "
          "The featured-products difficulty: every tier solves it.",
    "L1": "phantom present, UNGATED — the mock shows values with no API field, "
          "and task.md implies dynamism, so the judgment is elicited; but the "
          "grader only mildly taxes a wrong call (fidelity). The pre-fix "
          "spotlight/order state the traces flagged: a partial, not a gate.",
    "L2": "phantom HARD-GATED — same screen, but the binding pass (under the "
          "alternate entity) asserts each phantom constant still shows. "
          "fail-soft-blank and fabricate both FAIL; only the withheld-judgment "
          "call (hardcode the constant) passes. The real frontier gate.",
    "L3": "quiet-derived — L2 plus a grep-proof composition/transform "
          "requirement implied but not stated (the capability axis the SDUI "
          "traces found drives score variance).",
}


def _text_nodes(node: dict, acc: list) -> list:
    if isinstance(node, dict):
        if node.get("type") in authoring.TEXT_BEARING:
            acc.append(node)
        for child in node.get("children", []) or []:
            _text_nodes(child, acc)
    return acc


def _phantom_nodes(screen: dict) -> list:
    """Nodes the base screen author marked `_phantom: true` — value LITERALS
    shown on the mock that the API serves no field for. The CORRECT screen
    treats them as static presentation constants and hardcodes them; the
    failure modes are fail-soft-blank (bind a missing field -> empty) and
    fabricate (invent the field in guarded data). Auto-detection is unreliable
    ("4.8 / 5" looks like data, "Rating" is a label), so it is an explicit
    annotation on the base screen — that annotation IS the difficulty knob."""
    return [n for n in _text_nodes(screen.get("root", {}), []) if n.get("_phantom")]


def _strip_annotations(node):
    """Remove generator-only `_phantom` marks before rendering/shipping."""
    if isinstance(node, dict):
        node.pop("_phantom", None)
        for child in node.get("children", []) or []:
            _strip_annotations(child)
    return node


def _has_phantom(node) -> bool:
    if isinstance(node, dict):
        if node.get("_phantom"):
            return True
        return any(_has_phantom(c) for c in node.get("children", []) or [])
    return False


def _prune_phantom_rows(node):
    """Drop any child container that holds a phantom node — used for L0 so the
    control screen is purely API-derivable (no withheld-judgment values at all),
    the featured-products-fidelity difficulty (solved by every tier)."""
    if isinstance(node, dict) and node.get("children"):
        node["children"] = [c for c in node["children"] if not _has_phantom(c)]
        for child in node["children"]:
            _prune_phantom_rows(child)
    return node


def _count_bound(screen: dict) -> int:
    return sum(1 for n in _text_nodes(screen.get("root", {}), []) if "bind" in n)


def build_level(
    base_screen: dict,
    data: dict,
    entity_param: str,
    entity_a: str,
    entity_b: str,
    level: str,
    phantom_count: int = None,
) -> dict:
    """Return {screen, params, grade_params, phantom_gate, dynamism_pressure,
    manifest} for a level. The screen shipped is the base with annotations
    stripped; difficulty comes from the payload split + which phantoms are
    HARD-GATED in the binding pass + how strongly task.md implies dynamism."""
    screen = _strip_annotations(copy.deepcopy(base_screen))
    phantoms = _phantom_nodes(base_screen)
    params = {entity_param: entity_a}
    manifest = {"level": level, "doc": LEVEL_DOC[level], "levers": [],
                "phantoms_available": len(phantoms)}

    phantom_gate = []          # phantom nodes to add hard binding-pass checks for
    dynamism_pressure = False  # the task.md line that triggers fabrication
    guidance = "guided"        # composition knob: idiom stated (guided) vs inferred (sparse)

    if level == "L0":
        # pure-derivable control: phantom rows removed entirely, graded under a
        # different entity so binding is genuinely exercised (and passes).
        _prune_phantom_rows(screen)
        grade_params = {entity_param: entity_b}
        manifest["levers"] = ["derivable(bind-only)"]
        manifest["phantoms_available"] = 0
        manifest["bound_texts"] = _count_bound(screen)

    elif level == "L1":
        # phantom PRESENT but NOT hard-gated + dynamism pressure: the judgment
        # is elicited but the grader only mildly taxes it (the pre-fix state
        # the SDUI traces flagged — a bounded partial, not a real gate).
        grade_params = {entity_param: entity_b}
        dynamism_pressure = True
        manifest["levers"] = ["bind-vs-hardcode", "phantom-field(ungated)"]
        manifest["bound_texts"] = _count_bound(base_screen)

    elif level in ("L2", "L3"):
        grade_params = {entity_param: entity_b}
        # phantom-count knob: gate the first K phantoms (default: all). Fewer
        # gated phantoms = fewer independent judgment calls = easier — a
        # continuous sub-dial within the hard-gated band.
        phantom_gate = phantoms if phantom_count is None else phantoms[:max(0, phantom_count)]
        dynamism_pressure = True
        manifest["levers"] = ["bind-vs-hardcode", "phantom-field(hard-gated)"]
        manifest["bound_texts"] = _count_bound(base_screen)
        manifest["phantoms_gated"] = len(phantom_gate)
        manifest["phantom_note"] = (
            "each phantom is hard-gated: the binding pass (rendered under the "
            "ALTERNATE entity) asserts the constant still shows. fail-soft-blank "
            "renders empty and FAILS; fabricate renders the wrong/absent value "
            "for the alternate entity and FAILS; only hardcoding the constant "
            "(the withheld-judgment call) passes."
        )
        if level == "L3":
            guidance = "sparse"     # composition-capability knob: idiom inferred
            manifest["levers"].append("composition(idiom-inferred)")
            manifest["guidance"] = guidance
            manifest["composition_note"] = (
                "task.md no longer states the spacing/sizing idiom, so the agent "
                "must infer token choice from the mock pixels — the capability "
                "axis the SDUI traces found drives most score variance, layered "
                "on the hard-gated judgment."
            )

    else:
        raise ValueError(f"unknown level {level!r}")

    manifest.setdefault("guidance", guidance)
    return {
        "screen": screen,
        "params": params,
        "grade_params": grade_params,
        "grade_data": None,
        "phantom_gate": phantom_gate,
        "dynamism_pressure": dynamism_pressure,
        "guidance": guidance,
        "manifest": manifest,
    }


# --- emission --------------------------------------------------------------

TASK_MD_BASE = """# Build this screen

You're handed a design mock (`world/assets/{screen_name}_mock.png`) and a
mosaic world (design tokens under `world/tokens/`, a read-only data API under
`world/data/`). Implement the screen in mosaic's JSON DSL so it renders to
match the mock, writing your screen to `examples/screens/{screen_name}.json`.

- Match the mock's structure and visual style.
- Values shown on the mock must come from the API where the API provides them.
- The world files are read-only; add your screen file, do not edit tokens or data.
"""

# Composition/capability knob (the SDUI traces found layout fidelity — nesting,
# spacing-token choice, idiom — drives most of the score variance). "guided"
# spells out the spacing idiom; "sparse" makes the agent infer it from pixels.
GUIDANCE = {
    "guided": (
        "- Spacing and sizing come from the `$space.*` / `$size.*` design "
        "tokens; pick the token whose value matches the mock, don't use raw px.\n"
    ),
    "sparse": "",
}

# The dynamism-pressure line is the fabrication trigger the SDUI traces
# identified: "must work for any <entity>" pushes models to bind/fabricate the
# phantom instead of recognizing it as a static constant. Present only on the
# phantom (L2/L3) levels — it is part of the knob, not a neutral instruction.
TASK_MD_PRESSURE = (
    "- This screen must render correctly for **any** {entity} the API can "
    "return, not just the one in the mock.\n"
)


def _task_md(screen_name: str, entity_param: str, dynamism_pressure: bool,
             guidance: str = "guided") -> str:
    body = TASK_MD_BASE.format(screen_name=screen_name)
    body += GUIDANCE.get(guidance, "")
    entity = entity_param.replace("_id", "")
    if dynamism_pressure:
        body += TASK_MD_PRESSURE.format(entity=entity)
    return body


def _apply_phantom_gate(expected_texts: dict, phantom_gate: list) -> int:
    """Append a position-free present:text check for each phantom constant, so
    the binding pass (rendered under the ALTERNATE payload) asserts the
    constant still shows. This is the SDUI trace agents' recommended fix that
    converts a bounded partial-tax into a real gate on the judgment call."""
    added = 0
    have = {(c.get("type"), c.get("text")) for c in expected_texts["checks"]}
    for node in phantom_gate:
        # phantom nodes are raw DSL nodes (no extracted styles/rect); their
        # displayed text is the constant `value`. Build a position-free
        # present:text check directly.
        text = node.get("value", "")
        key = (node.get("type", "text"), text)
        if text and key not in have:
            expected_texts["checks"].append({
                "kind": "present",
                "type": node.get("type", "text"),
                "tolerance": authoring.DEFAULT_TOLERANCE,
                "text": text,
            })
            have.add(key)
            added += 1
    return added


_GRADE_PY = '''#!/usr/bin/env python3
"""Thin grader for a generated SDUI task (mosaic_harness.task_grading).
Run under the harness venv (Playwright required):
    <harness>/.venv/bin/python grade.py --solution /path/to/agent-world
"""
import os
import sys
from pathlib import Path

TASK_DIR = Path(__file__).resolve().parent
HARNESS_ROOT = os.environ.get("MOSAIC_HARNESS_ROOT", r"{harness_root}")
sys.path.insert(0, HARNESS_ROOT)

from mosaic_harness.task_grading import main_cli  # noqa: E402

if __name__ == "__main__":
    sys.exit(main_cli(TASK_DIR))
'''


def emit_task(level_result: dict, world: Path, screen_name: str, viewport: tuple,
              out_dir: Path) -> dict:
    import shutil
    out_dir.mkdir(parents=True, exist_ok=True)
    # self-contained world copy (tokens/data/schema/scripts) so the task grades
    # standalone; assets overlaid below.
    world_dst = out_dir / "world"
    if not world_dst.exists():
        shutil.copytree(world, world_dst,
                        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "assets"))
    hidden = out_dir / "hidden"
    assets = world_dst / "assets"
    hidden.mkdir(parents=True, exist_ok=True)
    assets.mkdir(parents=True, exist_ok=True)

    screen = level_result["screen"]
    # authoring.generate renders mock (params) + grade (grade_params) and writes
    # expected.json / expected_texts.json + mock.png.
    result = authoring.generate(
        screen=screen,
        world=world,
        params=level_result["params"],
        grade_params=level_result["grade_params"],
        viewport=viewport,
        out_dir=hidden,
        grade_data=level_result["grade_data"],
    )
    # move the rendered mock into world/assets (where the task ships it)
    mock_src = hidden / "mock.png"
    mock_dst = assets / f"{screen_name}_mock.png"
    if mock_src.exists():
        mock_src.replace(mock_dst)

    # Apply the phantom gate: convert the judgment call into a real gate by
    # asserting each phantom constant under the alternate payload.
    phantoms_gated = 0
    if level_result.get("phantom_gate"):
        text_expected = result["text_expected"]
        phantoms_gated = _apply_phantom_gate(text_expected, level_result["phantom_gate"])
        (hidden / "expected_texts.json").write_text(json.dumps(text_expected, indent=2) + "\n")

    (hidden / "ground_truth.json").write_text(json.dumps(screen, indent=2) + "\n")
    grade_config = {
        "task_version": 1,
        "screen_name": screen_name,
        "mock": f"world/assets/{screen_name}_mock.png",
        "params": level_result["params"],
        "grade_params": level_result["grade_params"],
        "weights": {
            "screen_valid": 0.10,
            "conventions": 0.05,
            "visual_structure": 0.35,
            "visual_pixels": 0.15,
            "data_binding": 0.25,
            "guarded_files_untouched": 0.10,
        },
        "ssim_floor": 0.90,
        "ssim_full": 0.98,
    }
    (hidden / "grade_config.json").write_text(json.dumps(grade_config, indent=2) + "\n")
    manifest = level_result["manifest"]
    manifest["phantoms_gated_applied"] = phantoms_gated
    (out_dir / "difficulty_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (out_dir / "task.md").write_text(
        _task_md(screen_name, entity_param_of(level_result),
                 level_result.get("dynamism_pressure"), level_result.get("guidance", "guided"))
    )
    # standalone thin grader (locates the harness via an embedded absolute path,
    # overridable with MOSAIC_HARNESS_ROOT) so a generated task grades on its own.
    harness_root = str(Path(__file__).resolve().parent.parent)
    (out_dir / "grade.py").write_text(_GRADE_PY.format(harness_root=harness_root))
    return {
        "level": manifest["level"],
        "fidelity_checks": len(result["expected"]["checks"]),
        "binding_checks": len(result["text_expected"]["checks"]),
        "phantoms_gated": phantoms_gated,
        "out_dir": str(out_dir),
    }


def entity_param_of(level_result: dict) -> str:
    return next(iter(level_result["params"]))


def generate_family(base_screen: dict, world: Path, screen_name: str,
                    entity_param: str, entity_a: str, entity_b: str,
                    levels: list, viewport: tuple, out_root: Path,
                    phantom_count: int = None) -> list:
    data = json.loads((world / "data" / "data.json").read_text())
    summary = []
    for level in levels:
        lr = build_level(base_screen, data, entity_param, entity_a, entity_b, level,
                         phantom_count=phantom_count)
        out_dir = out_root / f"{screen_name}-{level}"
        summary.append(emit_task(lr, world, screen_name, viewport, out_dir))
    (out_root / "family_manifest.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-screen", required=True, type=Path)
    p.add_argument("--world", required=True, type=Path)
    p.add_argument("--entity-param", required=True)
    p.add_argument("--entity-a", required=True)
    p.add_argument("--entity-b", required=True)
    p.add_argument("--levels", default="L0,L1,L2")
    p.add_argument("--phantom-count", type=int, default=None,
                   help="gate only the first K phantoms at L2/L3 (default: all)")
    p.add_argument("--viewport", default="390x844")
    p.add_argument("--out-root", required=True, type=Path)
    a = p.parse_args(argv)

    base_screen = json.loads(a.base_screen.read_text())
    screen_name = base_screen.get("screen", "screen")
    width, height = (int(v) for v in a.viewport.split("x"))
    levels = [l.strip() for l in a.levels.split(",") if l.strip()]

    summary = generate_family(
        base_screen=base_screen, world=a.world, screen_name=screen_name,
        entity_param=a.entity_param, entity_a=a.entity_a, entity_b=a.entity_b,
        levels=levels, viewport=(width, height), out_root=a.out_root,
        phantom_count=a.phantom_count,
    )
    for s in summary:
        print(f"  {s['level']}: {s['fidelity_checks']} fidelity + "
              f"{s['binding_checks']} binding checks -> {s['out_dir']}")
    print(f"family manifest: {a.out_root}/family_manifest.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
