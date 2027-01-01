#!/usr/bin/env python3
"""Publish a daily DSE session onto the static website.

This command updates local HTML only. It never pushes, deploys, or purges a CDN.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pipeline.publish import publish
from pipeline.schema import PayloadError


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="Website root (default: current directory)")
    parser.add_argument("--data", default="data/daily_data.json", help="Daily JSON payload")
    parser.add_argument("--dry-run", action="store_true", help="Validate and report consistency only")
    parser.add_argument(
        "--overwrite-wrap",
        action="store_true",
        help="Regenerate the wrap HTML even if a published wrap already exists",
    )
    args = parser.parse_args()
    try:
        result = publish(
            Path(args.root).resolve(),
            Path(args.data).resolve(),
            dry_run=args.dry_run,
            overwrite_wrap=args.overwrite_wrap,
        )
    except (PayloadError, RuntimeError, FileNotFoundError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    after = result.get("after") or result.get("before")
    return 0 if after and after.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
