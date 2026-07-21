"""Verify a rendered screen against an expected-spec (+ optional design mock).

The report is raw verification data — task graders (grade.py per task) map it
onto checkpoint weights; this module never decides scores.

CLI:
    python -m mosaic_harness.verify --url http://localhost:5173/screen/settings \\
        --expected expected.json [--mock mock.png] [--screenshot shot.png] \\
        [--out report.json] [--viewport 390x844]
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Optional, Sequence

from PIL import Image

from mosaic_harness.expectations import check_expectations
from mosaic_harness.render import render_and_extract
from mosaic_harness.ssim import ssim_score


def verify(
    url: str,
    expected: dict,
    mock_path: Optional[Path] = None,
    screenshot_path: Optional[Path] = None,
    timeout_ms: int = 15000,
) -> dict:
    """Render url, run the expected-spec checks, optionally SSIM vs the mock."""
    viewport = expected.get("viewport", {})
    size: Sequence[int] = (viewport.get("width", 390), viewport.get("height", 844))
    checks_total = len(expected["checks"])

    if screenshot_path is None and mock_path is not None:
        screenshot_path = Path(tempfile.mkdtemp(prefix="mosaic-verify-")) / "render.png"

    try:
        extraction = render_and_extract(
            url, viewport=size, screenshot_path=screenshot_path, timeout_ms=timeout_ms
        )
    except Exception as exc:  # render never completed — nothing is verifiable
        return {
            "render_ok": False,
            "error": str(exc),
            "screen": None,
            "checks": [],
            "checks_passed": 0,
            "checks_total": checks_total,
        }

    results = check_expectations(extraction["nodes"], expected)
    report = {
        "render_ok": True,
        "screen": extraction["screen"],
        "viewport": extraction["viewport"],
        "checks": results,
        "checks_passed": sum(1 for r in results if r["ok"]),
        "checks_total": checks_total,
    }
    if screenshot_path is not None:
        report["screenshot"] = str(screenshot_path)
    if mock_path is not None:
        with Image.open(mock_path) as mock, Image.open(screenshot_path) as shot:
            if mock.size != shot.size:
                mock = mock.resize(shot.size)
                report["mock_resized"] = True
            report["ssim"] = round(ssim_score(shot, mock), 4)
    return report


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--expected", required=True, type=Path)
    parser.add_argument("--mock", type=Path)
    parser.add_argument("--screenshot", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--timeout-ms", type=int, default=15000)
    args = parser.parse_args(argv)

    report = verify(
        args.url,
        expected=json.loads(args.expected.read_text()),
        mock_path=args.mock,
        screenshot_path=args.screenshot,
        timeout_ms=args.timeout_ms,
    )
    text = json.dumps(report, indent=2)
    print(text)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
