#!/usr/bin/env python3
"""Token-discipline tripwire (see CLAUDE.md).

Every visual value in a screen document must be a `$group.name` token
reference. Raw hex colors, pixel strings, or non-token values in style
fields are violations. tokens/tokens.json is the only home of raw values.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCREENS_DIR = ROOT / "examples" / "screens"

TOKEN_REF = re.compile(r"^\$[a-z][a-z0-9_]*(\.[a-z0-9_]+)+$")
STYLE_FIELDS = {"spacing", "padding", "style", "variant", "size"}
RAW_HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
RAW_PX = re.compile(r"\b\d+px\b")


def check_node(node: dict, path: str, violations: list[str], filename: str) -> None:
    for field, value in node.items():
        if field in STYLE_FIELDS:
            if not (isinstance(value, str) and TOKEN_REF.match(value)):
                violations.append(
                    f"{filename}: {path}.{field} = {value!r} is not a token reference"
                )
        if isinstance(value, str) and (RAW_HEX.search(value) or RAW_PX.search(value)):
            violations.append(f"{filename}: {path}.{field} contains a raw visual value: {value!r}")
    for i, child in enumerate(node.get("children", [])):
        check_node(child, f"{path}.children[{i}]", violations, filename)


def main() -> int:
    violations: list[str] = []
    for screen_file in sorted(SCREENS_DIR.glob("*.json")):
        doc = json.loads(screen_file.read_text())
        check_node(doc["root"], "root", violations, screen_file.name)
    if violations:
        print("Token-discipline violations found:\n")
        print("\n".join(violations))
        return 1
    print("Conventions OK.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
