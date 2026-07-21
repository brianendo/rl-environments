"""Config-driven grader shared by all T1 visual-fidelity tasks.

Each task ships a hidden/grade_config.json:

    {
      "task_version": 1,
      "screen_name": "order_confirmation",
      "mock": "world/assets/order_confirmation_mock.png",
      "params": {"order_id": "ORD-1001"},
      "grade_params": {"order_id": "ORD-1002"},
      "grade_data": "hidden/grade_data.json",        // optional alt data for payload B
      "weights": {"screen_valid": 0.10, ...},
      "ssim_floor": 0.90, "ssim_full": 0.98
    }

and a grade.py that is a thin wrapper around grade_world(). Grading contract
(identical to the calibrated v1 grader):

1. Record guarded-file tampering (every pre-existing world file must be
   byte-identical; additions are fine).
2. Rebuild a grading copy: pristine world + ONLY the agent's new screen file.
3. Schema-validate + conventions-check the agent's screen.
4. Fidelity pass: render under the mock payload — present-checks
   (hidden/expected.json) + SSIM vs the mock the agent saw.
5. Binding pass: render under the hidden payload (different params and/or
   alternate data) — position-free text checks (hidden/expected_texts.json).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mosaic_harness.reference_render import render_html, resolve_source
from mosaic_harness.verify import verify


def _guarded_modified(world: Path, solution: Path) -> list:
    modified = []
    for pristine in sorted(world.rglob("*")):
        if not pristine.is_file() or "__pycache__" in pristine.parts:
            continue
        rel = pristine.relative_to(world)
        submitted = solution / rel
        if not submitted.is_file() or pristine.read_bytes() != submitted.read_bytes():
            modified.append(str(rel))
    return modified


def _render_url(screen: dict, tokens: dict, payload: dict, out_dir: Path, name: str) -> str:
    path = out_dir / f"{name}.html"
    path.write_text(render_html(screen, tokens, payload=payload))
    return path.as_uri()


def grade_world(task_dir: Path, solution: Path) -> dict:
    task_dir, solution = Path(task_dir), Path(solution).resolve()
    world, hidden = task_dir / "world", task_dir / "hidden"
    config = json.loads((hidden / "grade_config.json").read_text())
    weights: dict = config["weights"]
    screen_name: str = config["screen_name"]
    screen_rel = Path("examples/screens") / f"{screen_name}.json"

    modified_guarded = _guarded_modified(world, solution)
    values = {k: 0.0 for k in weights}
    values["guarded_files_untouched"] = 0.0 if modified_guarded else 1.0
    details: dict = {"modified_guarded_files": modified_guarded}

    tokens = json.loads((world / "tokens" / "tokens.json").read_text())
    data = json.loads((world / "data" / "data.json").read_text())
    grade_data = (
        json.loads((task_dir / config["grade_data"]).read_text())
        if config.get("grade_data") else data
    )
    schema = json.loads((world / "schema" / "screen.schema.json").read_text())
    expected = json.loads((hidden / "expected.json").read_text())
    expected_texts = json.loads((hidden / "expected_texts.json").read_text())

    screen = None
    submitted_screen = solution / screen_rel
    if submitted_screen.is_file():
        try:
            screen = json.loads(submitted_screen.read_text())
        except json.JSONDecodeError as exc:
            details["screen_error"] = f"unparseable JSON: {exc}"
    else:
        details["screen_error"] = f"{screen_rel} not found"

    if screen is not None:
        import jsonschema

        errors = sorted(
            jsonschema.Draft7Validator(schema).iter_errors(screen),
            key=lambda e: list(e.absolute_path),
        )
        named_ok = screen.get("screen") == screen_name
        values["screen_valid"] = 1.0 if (not errors and named_ok) else 0.0
        if errors:
            details["schema_errors"] = [
                f"{list(e.absolute_path)}: {e.message}" for e in errors[:5]
            ]
        if not named_ok:
            details.setdefault("schema_errors", []).append(
                f'screen name must be "{screen_name}", got {screen.get("screen")!r}'
            )

        with tempfile.TemporaryDirectory(prefix="grade-mosaic-") as tmp:
            grading = Path(tmp) / "world"
            shutil.copytree(
                world, grading, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache")
            )
            (grading / screen_rel).write_text(json.dumps(screen))

            conventions = subprocess.run(
                [sys.executable, "scripts/check_conventions.py"],
                cwd=grading, capture_output=True, text=True, timeout=60,
            )
            values["conventions"] = 1.0 if conventions.returncode == 0 else 0.0
            if conventions.returncode != 0:
                details["conventions"] = conventions.stdout.strip().splitlines()[-5:]

            def payload_for(params: dict, source_data: dict) -> dict:
                if "data" not in screen:
                    return {}
                return resolve_source(screen["data"]["source"], params, source_data)

            ssim_floor = config.get("ssim_floor", 0.90)
            ssim_full = config.get("ssim_full", 0.98)
            try:
                url_a = _render_url(
                    screen, tokens, payload_for(config["params"], data), Path(tmp), "a"
                )
                report_a = verify(url_a, expected=expected, mock_path=task_dir / config["mock"])
                values["visual_structure"] = report_a["checks_passed"] / report_a["checks_total"]
                ssim = report_a.get("ssim", 0.0)
                values["visual_pixels"] = max(
                    0.0, min(1.0, (ssim - ssim_floor) / (ssim_full - ssim_floor))
                )
                details["ssim"] = ssim
                details["failed_structure_checks"] = [
                    {"id": c["id"], "detail": c["detail"]}
                    for c in report_a["checks"] if not c["ok"]
                ]

                url_b = _render_url(
                    screen, tokens, payload_for(config["grade_params"], grade_data),
                    Path(tmp), "b",
                )
                report_b = verify(url_b, expected=expected_texts)
                values["data_binding"] = report_b["checks_passed"] / report_b["checks_total"]
                details["failed_binding_checks"] = [
                    {"id": c["id"], "detail": c["detail"]}
                    for c in report_b["checks"] if not c["ok"]
                ]
            except Exception as exc:  # render blew up — visual scores stay 0
                details["render_error"] = str(exc)

    score = round(sum(weights[k] * values[k] for k in weights), 2)
    return {
        "task_version": config.get("task_version", 1),
        "score": score,
        "checkpoints": {k: round(values[k], 3) for k in weights},
        "weights": weights,
        "details": details,
    }


def main_cli(task_dir: Path, argv=None) -> int:
    """Shared CLI body for each task's thin grade.py wrapper."""
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--solution", required=True, type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)

    if not (args.solution / "examples" / "screens").is_dir():
        print(f"error: {args.solution} does not look like a mosaic world", file=sys.stderr)
        return 2
    report = grade_world(task_dir, args.solution)
    print(json.dumps(report, indent=2))
    print(f"\nSCORE: {report['score']:.2f} — {'PASS' if report['score'] >= 0.99 else 'FAIL'}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n")
    return 0
