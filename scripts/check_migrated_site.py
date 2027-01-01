#!/usr/bin/env python3
"""Verify migrated page coverage and internal links in the Astro build."""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "astro-demo" / "dist"
COVERAGE = ROOT / "docs" / "demo" / "page-coverage.json"
OUT = ROOT / "docs" / "demo" / "link-check.json"


def route_file(route: str) -> Path:
    if route == "/":
        return DIST / "index.html"
    return DIST / route.lstrip("/") / "index.html"


def main() -> int:
    coverage = json.loads(COVERAGE.read_text(encoding="utf-8"))
    missing = []
    present = []
    for item in coverage["migrated"]:
        path = route_file(item["route"])
        if path.exists():
            present.append(item["route"])
        else:
            missing.append(item)

    broken = []
    checked = 0
    for html_path in DIST.rglob("*.html"):
        if not html_path.is_file():
            continue
        text = html_path.read_text(encoding="utf-8", errors="replace")
        for href in re.findall(r'''(?:href|src)=["']([^"']+)["']''', text):
            if href.startswith(("http://", "https://", "mailto:", "tel:", "#", "javascript:", "data:")):
                continue
            if href.startswith("/cdn-cgi/"):
                continue
            parsed = urlparse(href)
            path = unquote(parsed.path)
            if not path or path.startswith("//"):
                continue
            checked += 1
            target = DIST / path.lstrip("/")
            candidates = [
                target,
                Path(str(target) + ".html"),
                target / "index.html",
            ]
            if path.endswith(".html"):
                candidates.append(DIST / path.lstrip("/") )
            if not any(c.exists() for c in candidates):
                broken.append({"from": str(html_path.relative_to(DIST)), "href": href})

    # unique broken
    uniq = []
    seen = set()
    for item in broken:
        key = (item["from"], item["href"])
        if key not in seen:
            seen.add(key)
            uniq.append(item)

    result = {
        "migrated_expected": coverage["migrated_count"],
        "migrated_present": len(present),
        "missing_routes": missing,
        "skipped": coverage["skipped"],
        "internal_refs_checked": checked,
        "broken_count": len(uniq),
        "broken": uniq[:200],
    }
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"routes {len(present)}/{coverage['migrated_count']} missing={len(missing)} broken={len(uniq)} checked={checked}")
    for item in missing:
        print("MISSING", item["route"])
    for item in uniq[:30]:
        print("BROKEN", item["from"], item["href"])
    return 0 if not missing and not uniq else 2


if __name__ == "__main__":
    raise SystemExit(main())
