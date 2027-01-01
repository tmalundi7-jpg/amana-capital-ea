"""Publish one trading session onto the static site. Never deploys."""
from __future__ import annotations

import json
from pathlib import Path

from pipeline.compute import enrich_stocks
from pipeline.consistency import evaluate
from pipeline.pages import (
    update_archive,
    update_current_prices,
    update_heatmap,
    update_homepage,
    update_market_intelligence,
)
from pipeline.schema import validate_payload
from pipeline.wrap import write_wrap


def load_payload(path: Path) -> dict:
    return validate_payload(json.loads(path.read_text(encoding="utf-8")))


def publish(
    root: Path,
    data_file: Path,
    *,
    dry_run: bool = False,
    overwrite_wrap: bool = False,
) -> dict:
    data = load_payload(data_file)
    stocks = enrich_stocks(data)
    before = evaluate(root, expected_date=data["date"], expected_dsei=float(data["dsei"]))
    if dry_run:
        return {"dry_run": True, "before": before, "date": data["date"]}

    update_homepage(root, data, stocks)
    update_current_prices(root, data, stocks)
    update_market_intelligence(root, data, stocks)
    update_archive(root, data)
    update_heatmap(root, stocks)
    wrap_path = write_wrap(root, data, stocks, overwrite=overwrite_wrap)
    after = evaluate(root, expected_date=data["date"], expected_dsei=float(data["dsei"]))
    return {
        "dry_run": False,
        "date": data["date"],
        "wrap": str(wrap_path.name),
        "before": before,
        "after": after,
    }
