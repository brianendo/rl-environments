"""Playwright render + extraction against instrumented fixture pages."""
from pathlib import Path

import pytest
from PIL import Image

from mosaic_harness.render import render_and_extract

FIXTURES = Path(__file__).parent / "fixtures"


def _url(name: str) -> str:
    return (FIXTURES / name).as_uri()


@pytest.fixture(scope="module")
def good():
    return render_and_extract(_url("settings_good.html"), viewport=(390, 700))


def test_extracts_screen_name_and_all_nodes(good):
    assert good["screen"] == "settings"
    paths = [n["path"] for n in good["nodes"]]
    assert paths == [
        "0", "0.0", "0.1", "0.2", "0.2.0", "0.2.1", "0.3", "0.3.0", "0.3.1", "0.4",
    ]


def test_extracts_computed_styles(good):
    by_path = {n["path"]: n for n in good["nodes"]}
    title = by_path["0.0"]
    assert title["type"] == "text"
    assert title["styles"]["fontSize"] == "24px"
    assert title["styles"]["fontWeight"] == "700"
    root = by_path["0"]
    assert root["styles"]["flexDirection"] == "column"
    assert root["styles"]["gap"] == "8px"


def test_layout_geometry_reflects_flexbox(good):
    by_path = {n["path"]: n for n in good["nodes"]}
    row_a, row_b = by_path["0.2"]["rect"], by_path["0.3"]["rect"]
    # stack gap of 8px between the two rows
    assert row_b["y"] - (row_a["y"] + row_a["height"]) == pytest.approx(8, abs=0.5)
    # padding 24 on the stack: rows start at x=24 in a 390 viewport
    assert row_a["x"] == pytest.approx(24, abs=0.5)
    assert row_a["width"] == pytest.approx(390 - 48, abs=0.5)


def test_screenshot_written_at_viewport_size(tmp_path):
    shot = tmp_path / "settings.png"
    render_and_extract(_url("settings_good.html"), viewport=(390, 700), screenshot_path=shot)
    with Image.open(shot) as img:
        assert img.size == (390, 700)


def test_waits_for_delayed_ready_signal():
    result = render_and_extract(_url("delayed_ready.html"), viewport=(200, 200))
    assert result["screen"] == "tiny"
    assert [n["path"] for n in result["nodes"]] == ["0", "0.0"]


def test_missing_ready_signal_times_out_with_clear_error():
    with pytest.raises(RuntimeError, match="data-m-ready"):
        render_and_extract(_url("never_ready.html"), viewport=(200, 200), timeout_ms=800)
