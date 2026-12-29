#!/usr/bin/env python3
"""Run a local before/after demo of the publishing upgrade.

Copies the current site into demo sandboxes, runs the legacy generator and the
new pipeline, and writes a comparison report. Does not push or deploy.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "demo_output"
BEFORE = DEMO / "before"
AFTER = DEMO / "after"
FIXTURE = ROOT / "data" / "fixtures" / "2026-12-21.json"
COPY_NAMES = [
    "index.html",
    "current-prices.html",
    "market-intelligence.html",
    "market-intelligence-archive.html",
    "script.min.js",
    "style.css",
    "style.min.css",
    "dse-wrap-2026-12-21.html",
    "dse-wrap-2026-12-18.html",
    "favicon.ico",
    "favicon-48x48.png",
    "favicon-192x192.png",
]


def copy_site(dest: Path) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    for name in COPY_NAMES:
        src = ROOT / name
        if src.exists():
            shutil.copy2(src, dest / name)
    assets = ROOT / "assets"
    if assets.exists():
        shutil.copytree(assets, dest / "assets")
    images = ROOT / "images"
    if images.exists():
        shutil.copytree(images, dest / "images")
    data_dir = dest / "data"
    data_dir.mkdir()
    shutil.copy2(ROOT / "data" / "daily_data.json", data_dir / "daily_data.json")
    shutil.copy2(ROOT / "data" / "ticker_map.json", data_dir / "ticker_map.json")
    templates = ROOT / "templates"
    if templates.exists():
        shutil.copytree(templates, dest / "templates")


def run_legacy(dest: Path) -> dict:
    proc = subprocess.run(
        [sys.executable, str(ROOT / "legacy" / "generate_daily_update_legacy.py")],
        cwd=dest,
        capture_output=True,
        text=True,
    )
    prices = (dest / "current-prices.html").read_text(encoding="utf-8")
    home = (dest / "index.html").read_text(encoding="utf-8")
    return {
        "returncode": proc.returncode,
        "stdout": proc.stdout[-2000:],
        "stderr": proc.stderr[-2000:],
        "homepage_still_21_dec": "21 December 2026" in home,
        "prices_still_stale_dsei": "4,572.74" in prices,
        "prices_table_contains_july_ticker_close": "2,800" in prices and "CRDB" in prices,
    }


def main() -> int:
    sys.path.insert(0, str(ROOT))
    from pipeline.consistency import evaluate
    from pipeline.publish import publish

    DEMO.mkdir(exist_ok=True)
    copy_site(BEFORE)
    copy_site(AFTER)

    baseline = evaluate(BEFORE, expected_date="2026-12-21", expected_dsei=4451.62)
    legacy = run_legacy(BEFORE)
    after_legacy = evaluate(BEFORE, expected_date="2026-12-21", expected_dsei=4451.62)

    published = publish(AFTER, FIXTURE, overwrite_wrap=False)
    report = {
        "constraint": "Local demo only. Nothing was pushed or deployed.",
        "baseline": baseline,
        "legacy_generator": legacy,
        "after_legacy": after_legacy,
        "new_pipeline": published,
    }
    (DEMO / "before_after_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    lines = [
        "Amana Capital EA — publishing upgrade demo",
        "Local only. Nothing pushed or deployed.",
        "",
        "BASELINE (current published pages)",
        f"  consistent: {baseline['ok']}",
        *[f"  - {issue}" for issue in baseline["issues"]],
        "",
        "LEGACY generate_daily_update.py on a copy of the site",
        f"  return code: {legacy['returncode']}",
        f"  homepage still 21 Dec: {legacy['homepage_still_21_dec']}",
        f"  prices still show stale DSEI 4,572.74: {legacy['prices_still_stale_dsei']}",
        f"  prices table rewritten with stale July closes: {legacy['prices_table_contains_july_ticker_close']}",
        f"  consistent after legacy run: {after_legacy['ok']}",
        *[f"  - {issue}" for issue in after_legacy["issues"]],
        "",
        "NEW pipeline replay of the published 21 Dec 2026 session",
        f"  wrap: {published['wrap']}",
        f"  consistent after upgrade: {published['after']['ok']}",
        *[f"  - {issue}" for issue in published["after"]["issues"]],
        "",
        f"Open {AFTER / 'index.html'} and {AFTER / 'current-prices.html'} to review.",
    ]
    text = "\n".join(lines) + "\n"
    (DEMO / "before_after_report.txt").write_text(text, encoding="utf-8")
    print(text)
    return 0 if published["after"]["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
