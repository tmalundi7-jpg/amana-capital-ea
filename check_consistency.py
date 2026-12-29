#!/usr/bin/env python3
"""Report whether the public market pages agree on the latest session."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from pipeline.consistency import evaluate


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--date")
    parser.add_argument("--dsei", type=float)
    args = parser.parse_args()
    result = evaluate(Path(args.root), expected_date=args.date, expected_dsei=args.dsei)
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
