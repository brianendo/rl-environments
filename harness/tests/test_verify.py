"""End-to-end: render → extract → checks → SSIM → grade-style report."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from mosaic_harness.render import render_and_extract
from mosaic_harness.verify import verify

FIXTURES = Path(__file__).parent / "fixtures"
EXPECTED = FIXTURES / "settings_expected.json"


def _url(name: str) -> str:
    return (FIXTURES / name).as_uri()


@pytest.fixture(scope="module")
def mock_png(tmp_path_factory):
    """The 'design mock' = a screenshot of the faithful render."""
    path = tmp_path_factory.mktemp("mock") / "settings_mock.png"
    render_and_extract(_url("settings_good.html"), viewport=(390, 700), screenshot_path=path)
    return path


def test_faithful_render_passes_everything(mock_png, tmp_path):
    report = verify(
        _url("settings_good.html"),
        expected=json.loads(EXPECTED.read_text()),
        mock_path=mock_png,
        screenshot_path=tmp_path / "shot.png",
    )
    assert report["render_ok"]
    assert report["screen"] == "settings"
    assert report["checks_passed"] == report["checks_total"] == 10
    assert report["ssim"] == pytest.approx(1.0, abs=0.005)
    assert (tmp_path / "shot.png").exists()


def test_unfaithful_render_fails_the_right_checks(mock_png, tmp_path):
    report = verify(
        _url("settings_bad.html"),
        expected=json.loads(EXPECTED.read_text()),
        mock_path=mock_png,
        screenshot_path=tmp_path / "shot.png",
    )
    failed = {r["id"] for r in report["checks"] if not r["ok"]}
    assert "node:0.0" in failed  # title 18px instead of 24px
    assert "node:0.2.1" in failed  # wrong button colors
    assert "node:0.4" in failed  # caption missing entirely
    assert "gap:0.2->0.3" in failed  # stack gap 12 instead of 8
    assert "node:0.1" not in failed  # spacer untouched — still passes
    assert report["ssim"] < 0.98
    assert report["checks_passed"] < report["checks_total"]


def test_render_failure_yields_zero_passed_not_crash():
    report = verify(
        _url("never_ready.html"),
        expected=json.loads(EXPECTED.read_text()),
        timeout_ms=800,
    )
    assert not report["render_ok"]
    assert report["checks_passed"] == 0
    assert report["checks_total"] == 10
    assert "data-m-ready" in report["error"]


def test_cli_writes_report_json(mock_png, tmp_path):
    out = tmp_path / "report.json"
    proc = subprocess.run(
        [
            sys.executable, "-m", "mosaic_harness.verify",
            "--url", _url("settings_good.html"),
            "--expected", str(EXPECTED),
            "--mock", str(mock_png),
            "--out", str(out),
        ],
        capture_output=True,
        text=True,
        cwd=Path(__file__).parent.parent,
    )
    assert proc.returncode == 0, proc.stderr
    report = json.loads(out.read_text())
    assert report["checks_passed"] == 10
    assert "ssim" in report
