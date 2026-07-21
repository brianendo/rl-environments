#!/usr/bin/env python3
"""Generate vendor monthly statement CSVs (QA reference implementation).

Usage: python scripts/generate_statements.py --from 2026-04 --to 2026-06
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services.statements.vendor_summary import month_summaries  # noqa: E402

COLUMNS = ["vendor", "month", "charged_share_cents", "refund_cents",
           "fee_cents", "net_payout_cents"]


def month_range(start: str, end: str) -> list[str]:
    y, m = map(int, start.split("-"))
    ey, em = map(int, end.split("-"))
    months = []
    while (y, m) <= (ey, em):
        months.append(f"{y:04d}-{m:02d}")
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return months


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--from", dest="start", required=True)
    parser.add_argument("--to", dest="end", required=True)
    args = parser.parse_args()

    out_dir = ROOT / "exports" / "vendor_statements"
    out_dir.mkdir(parents=True, exist_ok=True)
    for month in month_range(args.start, args.end):
        rows = []
        for vendor, s in month_summaries(month).items():
            rows.append({
                "vendor": vendor,
                "month": month,
                "charged_share_cents": s["charged_share"].to_cents(),
                "refund_cents": s["refund"].to_cents(),
                "fee_cents": s["fee"].to_cents(),
                "net_payout_cents": s["net_payout"].to_cents(),
            })
        with (out_dir / f"{month}.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
