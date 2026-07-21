"""Deterministic assertions: expected-spec checks against an extracted node tree.

Node format is what extract.py produces: path/type/rect/styles, where styles
hold raw computed-CSS strings ("24px", "rgb(34, 34, 30)", "700").
"""
from mosaic_harness.expectations import check_expectations

NODES = [
    {
        "path": "0",
        "type": "stack",
        "rect": {"x": 0.0, "y": 0.0, "width": 390.0, "height": 400.0},
        "styles": {
            "display": "flex",
            "flexDirection": "column",
            "gap": "8px",
            "padding": "24px",
            "alignItems": "stretch",
            "backgroundColor": "rgb(247, 245, 240)",
        },
    },
    {
        "path": "0.0",
        "type": "text",
        "rect": {"x": 24.0, "y": 24.0, "width": 342.0, "height": 28.8},
        "styles": {"fontSize": "24px", "fontWeight": "700", "color": "rgb(34, 34, 30)"},
    },
    {
        "path": "0.1",
        "type": "row",
        "rect": {"x": 24.0, "y": 60.8, "width": 342.0, "height": 40.0},
        "styles": {"display": "flex", "flexDirection": "row", "gap": "8px"},
    },
    {
        "path": "0.2",
        "type": "row",
        "rect": {"x": 24.0, "y": 108.8, "width": 342.0, "height": 40.0},
        "styles": {"display": "flex", "flexDirection": "row", "gap": "8px"},
    },
]


def _by_id(results):
    return {r["id"]: r for r in results}


def test_passing_node_check_with_px_weight_and_hex_color():
    spec = {
        "checks": [
            {
                "path": "0.0",
                "type": "text",
                "styles": {"fontSize": 24, "fontWeight": 700, "color": "#22221E"},
            }
        ]
    }
    results = check_expectations(NODES, spec)
    assert len(results) == 1
    assert results[0]["ok"], results[0]["detail"]


def test_failing_style_names_the_offending_prop():
    spec = {"checks": [{"path": "0.0", "styles": {"fontSize": 18}}]}
    (result,) = check_expectations(NODES, spec)
    assert not result["ok"]
    assert "fontSize" in result["detail"]


def test_missing_path_fails():
    spec = {"checks": [{"path": "0.9"}]}
    (result,) = check_expectations(NODES, spec)
    assert not result["ok"]
    assert "0.9" in result["detail"]


def test_wrong_component_type_fails():
    spec = {"checks": [{"path": "0.0", "type": "button"}]}
    (result,) = check_expectations(NODES, spec)
    assert not result["ok"]


def test_rect_check_respects_tolerance():
    spec = {
        "checks": [
            {"path": "0.0", "rect": {"x": 24, "height": 29}, "tolerance": 0.5},
            {"path": "0.0", "rect": {"x": 30}, "tolerance": 0.5},
        ]
    }
    ok_result, bad_result = check_expectations(NODES, spec)
    assert ok_result["ok"], ok_result["detail"]
    assert not bad_result["ok"]


def test_gap_between_siblings():
    # rows 0.1 and 0.2: gap = 108.8 - (60.8 + 40.0) = 8.0
    spec = {
        "checks": [
            {"kind": "gap", "a": "0.1", "b": "0.2", "axis": "y", "value": 8},
            {"kind": "gap", "a": "0.1", "b": "0.2", "axis": "y", "value": 16},
        ]
    }
    ok_result, bad_result = check_expectations(NODES, spec)
    assert ok_result["ok"], ok_result["detail"]
    assert not bad_result["ok"]
    assert "8.0" in bad_result["detail"]


def test_same_prop_across_paths():
    spec = {
        "checks": [
            {"kind": "same", "paths": ["0.1", "0.2"], "prop": "width"},
            {"kind": "same", "paths": ["0.0", "0.1"], "prop": "height"},
        ]
    }
    ok_result, bad_result = check_expectations(NODES, spec)
    assert ok_result["ok"], ok_result["detail"]
    assert not bad_result["ok"]


def test_string_style_compares_exactly():
    spec = {
        "checks": [
            {"path": "0", "styles": {"alignItems": "stretch"}},
            {"path": "0", "styles": {"alignItems": "center"}},
        ]
    }
    ok_result, bad_result = check_expectations(NODES, spec)
    assert ok_result["ok"], ok_result["detail"]
    assert not bad_result["ok"]


def test_text_assertion_on_node_check():
    nodes = [
        {"path": "0", "type": "text", "rect": {"x": 0, "y": 0, "width": 100, "height": 20},
         "styles": {"fontSize": "15px"}, "text": "Order ORD-1002"},
    ]
    spec = {"checks": [
        {"path": "0", "text": "Order ORD-1002"},
        {"path": "0", "text": "Order ORD-1001"},
    ]}
    ok_result, bad_result = check_expectations(nodes, spec)
    assert ok_result["ok"], ok_result["detail"]
    assert not bad_result["ok"]
    assert "ORD-1001" in bad_result["detail"]


PRESENT_NODES = [
    {"path": "0", "type": "stack", "rect": {"x": 0, "y": 0, "width": 390, "height": 700},
     "styles": {"gap": "16px"}, "text": "Order confirmed"},
    {"path": "0.0", "type": "text", "rect": {"x": 24, "y": 24, "width": 342, "height": 29},
     "styles": {"fontSize": "24px", "fontWeight": "700"}, "text": "Order confirmed"},
    {"path": "0.1", "type": "text", "rect": {"x": 24, "y": 61, "width": 342, "height": 17},
     "styles": {"fontSize": "12px", "fontWeight": "400"}, "text": "Order ORD-1002"},
]


def test_present_matches_by_type_and_rect_regardless_of_path():
    spec = {"checks": [{
        "kind": "present", "type": "text",
        "rect": {"x": 24, "y": 24, "width": 342, "height": 29},
        "styles": {"fontSize": 24, "fontWeight": 700},
        "text": "Order confirmed", "tolerance": 2,
    }]}
    (result,) = check_expectations(PRESENT_NODES, spec)
    assert result["ok"], result["detail"]


def test_present_fails_when_no_candidate_matches_rect():
    spec = {"checks": [{
        "kind": "present", "type": "text",
        "rect": {"x": 24, "y": 300, "width": 342, "height": 29}, "tolerance": 2,
    }]}
    (result,) = check_expectations(PRESENT_NODES, spec)
    assert not result["ok"]


def test_present_fails_when_rect_matches_but_styles_do_not():
    spec = {"checks": [{
        "kind": "present", "type": "text",
        "rect": {"x": 24, "y": 24, "width": 342, "height": 29},
        "styles": {"fontSize": 18}, "tolerance": 2,
    }]}
    (result,) = check_expectations(PRESENT_NODES, spec)
    assert not result["ok"]
    assert "fontSize" in result["detail"]


def test_present_wrong_text_names_the_text():
    spec = {"checks": [{
        "kind": "present", "type": "text",
        "rect": {"x": 24, "y": 61, "width": 342, "height": 17},
        "text": "Order ORD-1001", "tolerance": 2,
    }]}
    (result,) = check_expectations(PRESENT_NODES, spec)
    assert not result["ok"]
    assert "ORD-1001" in result["detail"]
