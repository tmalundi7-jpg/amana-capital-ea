"""Check that homepage, prices, intelligence, and archive agree on the session."""
from __future__ import annotations

import re
from pathlib import Path

from pipeline.formatters import fmt_index
from pipeline.io_utils import read


def _first(pattern: str, html: str) -> str | None:
    match = re.search(pattern, html, re.S)
    return match.group(1).strip() if match else None


def collect(root: Path) -> dict:
    index = read(root / "index.html")
    prices = read(root / "current-prices.html")
    mi = read(root / "market-intelligence.html")
    archive = read(root / "market-intelligence-archive.html")
    return {
        "home_dsei": _first(r'data-to="([0-9.]+)"', index),
        "home_as_of": _first(r"As of ([^.<]+)", index),
        "home_wrap": _first(r'href="/dse-wrap-([^"]+)" class="btn btn-gold"', index),
        "prices_dsei": _first(r'DSEI</div><div class="v">([^<]+)', prices),
        "prices_as_of": _first(r"End-of-Day, ([^<&]+)", prices),
        "mi_dsei": _first(r'id="mi-dsei">([^<]+)', mi),
        "mi_wrap": _first(r'href="/dse-wrap-([^"]+)"', mi),
        "archive_latest": _first(r'href="/dse-wrap-([^"]+)"', archive),
        "mi_stray_markup": ">>>" in mi,
    }


def evaluate(root: Path, expected_date: str | None = None, expected_dsei: float | None = None) -> dict:
    found = collect(root)
    issues = []
    dsei_values = {
        "homepage": found["home_dsei"],
        "current-prices": (found["prices_dsei"] or "").replace(",", ""),
        "market-intelligence": (found["mi_dsei"] or "").replace(",", ""),
    }
    unique = {v for v in dsei_values.values() if v}
    if len(unique) > 1:
        issues.append(f"DSEI mismatch across pages: {dsei_values}")
    if expected_dsei is not None:
        want = f"{expected_dsei:.2f}"
        for page, value in dsei_values.items():
            if value and abs(float(value) - expected_dsei) > 0.001:
                issues.append(f"{page} DSEI is {value}, expected {want}")
    if expected_date:
        if found["home_wrap"] != expected_date:
            issues.append(f"homepage wrap link is {found['home_wrap']}, expected {expected_date}")
        if found["mi_wrap"] != expected_date:
            issues.append(f"market-intelligence wrap link is {found['mi_wrap']}, expected {expected_date}")
        if found["archive_latest"] != expected_date:
            issues.append(f"archive latest wrap is {found['archive_latest']}, expected {expected_date}")
    if found["mi_stray_markup"]:
        issues.append("market-intelligence.html contains stray >>> markup")
    return {"ok": not issues, "issues": issues, "found": found, "expected_dsei_fmt": fmt_index(expected_dsei) if expected_dsei else None}
