"""Task-asset generation: render a ground-truth screen, derive expected-specs.

This is the T1 task factory. Given a ground-truth screen document and a world
(tokens + data), it produces:
  - mock.png            — the "design mock" handed to the agent
  - expected.json       — present-checks for the fidelity pass (mock payload)
  - expected_texts.json — text-bearing present-checks for the binding pass,
                          rendered under a DIFFERENT payload, so hardcoded
                          mock values fail where real bindings pass

All checks are `present` (type + rect matching, path-free): any DSL tree that
renders identically to the ground truth passes, regardless of structure.

CLI:
    python -m mosaic_harness.authoring --screen-json truth.json --world <dir> \\
        --param order_id=ORD-1001 --grade-param order_id=ORD-1002 \\
        --viewport 390x844 --out-dir <dir>
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from mosaic_harness.reference_render import render_html, resolve_source
from mosaic_harness.render import render_and_extract

# Which computed styles are asserted per component type. Geometry (rect) is
# always asserted; these add the visual identity on top.
STYLE_PROPS = {
    "text": ["fontSize", "fontWeight", "color"],
    "stack": ["flexDirection", "gap", "padding", "alignItems"],
    "row": ["flexDirection", "gap", "padding", "alignItems"],
    "card": ["backgroundColor", "borderRadius", "borderColor"],
    "button": ["backgroundColor", "color", "borderRadius"],
    "image": [],
    "spacer": [],
}
TEXT_BEARING = {"text", "button"}
DEFAULT_TOLERANCE = 2


def _present_check(node: dict, with_text: bool, with_rect: bool = True) -> dict:
    check = {
        "kind": "present",
        "type": node["type"],
        "tolerance": DEFAULT_TOLERANCE,
    }
    if with_rect:
        check["rect"] = {k: round(v, 1) for k, v in node["rect"].items()}
    styles = {
        prop: node["styles"][prop]
        for prop in STYLE_PROPS.get(node["type"], [])
        if node["styles"].get(prop) not in (None, "", "normal")
    }
    if styles:
        check["styles"] = styles
    if with_text and node["type"] in TEXT_BEARING:
        check["text"] = node.get("text", "")
    return check


def build_expected(extraction: dict) -> dict:
    """Full fidelity spec: every node becomes a present-check (with text)."""
    return {
        "screen": extraction.get("screen"),
        "viewport": extraction["viewport"],
        "checks": [_present_check(node, with_text=True) for node in extraction["nodes"]],
    }


def build_text_expected(extraction: dict, baseline: dict = None) -> dict:
    """Binding spec: the trap that separates bound data from hardcoded mock
    values. With a baseline (the mock-payload render), only payload-SENSITIVE
    texts are kept — nodes whose text differs between the two renders — so a
    fully hardcoded screen scores zero here, not half-credit from static
    labels that pass either way."""
    baseline_texts = (
        {node["path"]: node.get("text") for node in baseline["nodes"]} if baseline else {}
    )
    checks = []
    for node in extraction["nodes"]:
        if node["type"] not in TEXT_BEARING:
            continue
        if baseline and node.get("text") == baseline_texts.get(node["path"]):
            continue
        # position-free: binding correctness is judged by content, not layout
        checks.append(_present_check(node, with_text=True, with_rect=False))
    return {
        "screen": extraction.get("screen"),
        "viewport": extraction["viewport"],
        "checks": checks,
    }


def render_screen_to_url(
    screen: dict, tokens: dict, payload: dict, out_dir: Path, name: str
) -> str:
    path = out_dir / f"{name}.html"
    path.write_text(render_html(screen, tokens, payload=payload))
    return path.as_uri()


def generate(
    screen: dict,
    world: Path,
    params: dict,
    grade_params: dict,
    viewport: tuple,
    out_dir: Path,
    grade_data: Path = None,
) -> dict:
    """Produce mock.png + expected.json + expected_texts.json into out_dir.

    grade_data: optional alternate data.json the GRADING payload resolves
    against — gives param-less screens (e.g. /api/products) a binding trap.
    """
    tokens = json.loads((world / "tokens" / "tokens.json").read_text())
    data = json.loads((world / "data" / "data.json").read_text())
    alt_data = json.loads(grade_data.read_text()) if grade_data else data

    def payload_for(p: dict, source_data: dict = data) -> dict:
        if "data" not in screen:
            return {}
        return resolve_source(screen["data"]["source"], p, source_data)

    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="mosaic-author-") as tmp:
        tmp_dir = Path(tmp)
        mock_url = render_screen_to_url(screen, tokens, payload_for(params), tmp_dir, "mock")
        extraction_a = render_and_extract(
            mock_url, viewport=viewport, screenshot_path=out_dir / "mock.png"
        )
        grade_url = render_screen_to_url(
            screen, tokens, payload_for(grade_params, alt_data), tmp_dir, "grade"
        )
        extraction_b = render_and_extract(grade_url, viewport=viewport)

    expected = build_expected(extraction_a)
    text_expected = build_text_expected(extraction_b, baseline=extraction_a)
    (out_dir / "expected.json").write_text(json.dumps(expected, indent=2) + "\n")
    (out_dir / "expected_texts.json").write_text(json.dumps(text_expected, indent=2) + "\n")
    return {"expected": expected, "text_expected": text_expected}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screen-json", required=True, type=Path)
    parser.add_argument("--world", required=True, type=Path)
    parser.add_argument("--param", action="append", default=[], metavar="KEY=VALUE")
    parser.add_argument("--grade-param", action="append", default=[], metavar="KEY=VALUE")
    parser.add_argument("--viewport", default="390x844")
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--grade-data", type=Path,
                        help="alternate data.json for the grading payload")
    args = parser.parse_args(argv)

    width, height = (int(v) for v in args.viewport.split("x"))
    result = generate(
        screen=json.loads(args.screen_json.read_text()),
        world=args.world,
        params=dict(p.split("=", 1) for p in args.param),
        grade_params=dict(p.split("=", 1) for p in args.grade_param),
        viewport=(width, height),
        out_dir=args.out_dir,
        grade_data=args.grade_data,
    )
    print(
        f"wrote {args.out_dir}/mock.png, expected.json "
        f"({len(result['expected']['checks'])} checks), expected_texts.json "
        f"({len(result['text_expected']['checks'])} checks)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
