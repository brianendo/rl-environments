"""Check an expected-spec against the node tree extracted from a rendered screen.

Spec format (JSON):
    {"checks": [
        {"path": "0.0", "type": "text",
         "styles": {"fontSize": 24, "fontWeight": 700, "color": "#22221E"},
         "rect": {"x": 24, "height": 29}, "tolerance": 1},
        {"kind": "gap", "a": "0.1", "b": "0.2", "axis": "y", "value": 8, "tolerance": 1},
        {"kind": "same", "paths": ["0.1", "0.2"], "prop": "width", "tolerance": 1}
    ]}

Style values compare by kind: colors parse hex/rgb() to RGBA, numeric values
parse "24px"/"700" to floats (with tolerance), everything else is exact string
equality. Rect props are numeric with tolerance.
"""
from __future__ import annotations

import re
from typing import Optional

STYLE_TOLERANCE = 0.5
RECT_TOLERANCE = 1.0

_HEX = re.compile(r"^#([0-9a-fA-F]{6})([0-9a-fA-F]{2})?$")
_RGB = re.compile(r"^rgba?\(([^)]+)\)$")
_NUMERIC = re.compile(r"^-?\d+(\.\d+)?(px)?$")


def _parse_color(value) -> Optional[tuple]:
    if not isinstance(value, str):
        return None
    match = _HEX.match(value.strip())
    if match:
        rgb = tuple(int(match.group(1)[i : i + 2], 16) for i in (0, 2, 4))
        alpha = int(match.group(2), 16) / 255 if match.group(2) else 1.0
        return rgb + (round(alpha, 3),)
    match = _RGB.match(value.strip())
    if match:
        parts = [p.strip() for p in match.group(1).split(",")]
        rgb = tuple(int(float(p)) for p in parts[:3])
        alpha = float(parts[3]) if len(parts) > 3 else 1.0
        return rgb + (round(alpha, 3),)
    return None


def _parse_number(value) -> Optional[float]:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str) and _NUMERIC.match(value.strip()):
        return float(value.strip().removesuffix("px"))
    return None


def _style_mismatch(prop: str, expected, actual, tolerance: float) -> Optional[str]:
    expected_color = _parse_color(expected)
    if expected_color is not None:
        if _parse_color(actual) != expected_color:
            return f"{prop}: expected {expected}, got {actual}"
        return None
    expected_number = _parse_number(expected)
    actual_number = _parse_number(actual)
    if expected_number is not None and actual_number is not None:
        if abs(expected_number - actual_number) > tolerance:
            return f"{prop}: expected {expected}, got {actual}"
        return None
    if str(expected) != str(actual):
        return f"{prop}: expected {expected!r}, got {actual!r}"
    return None


def _node_failures(check: dict, node: dict, include_rect: bool = True) -> list:
    failures = []
    if "type" in check and node.get("type") != check["type"]:
        failures.append(f"type: expected {check['type']}, got {node.get('type')}")
    tolerance = check.get("tolerance", STYLE_TOLERANCE)
    for prop, expected in check.get("styles", {}).items():
        mismatch = _style_mismatch(prop, expected, node["styles"].get(prop), tolerance)
        if mismatch:
            failures.append(mismatch)
    if include_rect:
        rect_tolerance = check.get("tolerance", RECT_TOLERANCE)
        for prop, expected in check.get("rect", {}).items():
            actual = node["rect"].get(prop)
            if actual is None or abs(float(expected) - float(actual)) > rect_tolerance:
                failures.append(f"rect.{prop}: expected {expected}, got {actual}")
    if "text" in check and node.get("text") != check["text"]:
        failures.append(f"text: expected {check['text']!r}, got {node.get('text')!r}")
    return failures


def _check_node(check: dict, by_path: dict) -> dict:
    path = check["path"]
    check_id = f"node:{path}"
    node = by_path.get(path)
    if node is None:
        return {"id": check_id, "ok": False, "detail": f"no node at path {path}"}
    failures = _node_failures(check, node)
    return {"id": check_id, "ok": not failures, "detail": "; ".join(failures)}


def _rect_matches(check: dict, node: dict) -> bool:
    tolerance = check.get("tolerance", RECT_TOLERANCE)
    return all(
        node["rect"].get(prop) is not None
        and abs(float(expected) - float(node["rect"][prop])) <= tolerance
        for prop, expected in check.get("rect", {}).items()
    )


def _check_present(check: dict, by_path: dict) -> dict:
    """Path-free: some node of this type at this rect must satisfy the check.

    Matching is by type + rect (within tolerance), so structurally different
    DSL trees that render identically still pass. Styles/text are then
    asserted on the geometric match.
    """
    rect = check.get("rect", {})
    if rect:
        label = f"({rect.get('x')},{rect.get('y')} {rect.get('width')}x{rect.get('height')})"
    else:
        label = repr(check.get("text", "?")[:30])
    check_id = f"present:{check.get('type', '?')}@{label}"
    candidates = [
        node
        for node in by_path.values()
        if ("type" not in check or node.get("type") == check["type"]) and _rect_matches(check, node)
    ]
    if not candidates:
        return {
            "id": check_id,
            "ok": False,
            "detail": f"no {check.get('type', 'node')} found at rect {label}",
        }
    best_failures = None
    for node in candidates:
        failures = _node_failures(check, node, include_rect=False)
        if not failures:
            return {"id": check_id, "ok": True, "detail": ""}
        if best_failures is None or len(failures) < len(best_failures):
            best_failures = failures
    return {"id": check_id, "ok": False, "detail": "; ".join(best_failures)}


def _check_gap(check: dict, by_path: dict) -> dict:
    check_id = f"gap:{check['a']}->{check['b']}"
    missing = [p for p in (check["a"], check["b"]) if p not in by_path]
    if missing:
        return {"id": check_id, "ok": False, "detail": f"no node at path {missing[0]}"}
    a, b = by_path[check["a"]]["rect"], by_path[check["b"]]["rect"]
    if check.get("axis", "y") == "y":
        gap = b["y"] - (a["y"] + a["height"])
    else:
        gap = b["x"] - (a["x"] + a["width"])
    tolerance = check.get("tolerance", RECT_TOLERANCE)
    ok = abs(gap - float(check["value"])) <= tolerance
    detail = "" if ok else f"expected gap {check['value']}, got {round(gap, 2)}"
    return {"id": check_id, "ok": ok, "detail": detail}


def _check_same(check: dict, by_path: dict) -> dict:
    prop = check["prop"]
    check_id = f"same:{prop}:{','.join(check['paths'])}"
    missing = [p for p in check["paths"] if p not in by_path]
    if missing:
        return {"id": check_id, "ok": False, "detail": f"no node at path {missing[0]}"}
    values = [by_path[p]["rect"][prop] for p in check["paths"]]
    tolerance = check.get("tolerance", RECT_TOLERANCE)
    ok = max(values) - min(values) <= tolerance
    detail = "" if ok else f"{prop} differs: " + ", ".join(
        f"{p}={round(v, 2)}" for p, v in zip(check["paths"], values)
    )
    return {"id": check_id, "ok": ok, "detail": detail}


_KINDS = {"gap": _check_gap, "same": _check_same, "present": _check_present}


def check_expectations(nodes: list, spec: dict) -> list:
    """Run every check in the spec; returns [{id, ok, detail}, ...] in order."""
    by_path = {node["path"]: node for node in nodes}
    results = []
    for check in spec["checks"]:
        handler = _KINDS.get(check.get("kind"), _check_node)
        results.append(handler(check, by_path))
    return results
