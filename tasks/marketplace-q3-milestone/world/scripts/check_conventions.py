#!/usr/bin/env python3
"""Convention tripwire (see CLAUDE.md).

All monetary arithmetic lives in libs/money. Everything else composes Money
operations. This script fails if service code touches raw cent math.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCAN_DIR = ROOT / "services"

FORBIDDEN = [
    (re.compile(r"\bround\("), "round() outside libs/money"),
    (re.compile(r"\bfloat\("), "float() outside libs/money"),
    (re.compile(r"\.cents\b"), "raw .cents access outside libs/money (use Money methods)"),
]


def main() -> int:
    violations = []
    for path in sorted(SCAN_DIR.rglob("*.py")):
        rel = path.relative_to(ROOT)
        for lineno, line in enumerate(path.read_text().splitlines(), start=1):
            for pattern, why in FORBIDDEN:
                if pattern.search(line):
                    violations.append(f"{rel}:{lineno}: {why}\n    {line.strip()}")
    if violations:
        print("Convention violations found:\n")
        print("\n".join(violations))
        return 1
    print("Conventions OK.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
