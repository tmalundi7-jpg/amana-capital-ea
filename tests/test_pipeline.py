from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from pipeline.compute import enrich_stocks, ranked_movers
from pipeline.consistency import evaluate
from pipeline.publish import publish
from pipeline.schema import PayloadError, validate_payload

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data" / "fixtures" / "2026-12-21.json"
SITE_FILES = [
    "index.html",
    "current-prices.html",
    "market-intelligence.html",
    "market-intelligence-archive.html",
    "script.min.js",
    "dse-wrap-2026-12-21.html",
    "dse-wrap-2026-12-18.html",
]


def _sandbox(tmp_path: Path) -> Path:
    for name in SITE_FILES:
        shutil.copy2(ROOT / name, tmp_path / name)
    return tmp_path


def test_fixture_validates():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    validate_payload(data)
    stocks = enrich_stocks(data)
    gainers, losers = ranked_movers(stocks)
    assert gainers[0]["ticker"] == "NMG"
    assert losers[0]["ticker"] == "MBP"
    assert data["dsei"] == 4451.62


def test_rejects_incomplete_payload():
    with pytest.raises(PayloadError):
        validate_payload({"date": "2026-12-21"})


def test_live_tree_currently_inconsistent():
    result = evaluate(ROOT, expected_date="2026-12-21", expected_dsei=4451.62)
    assert result["ok"] is False
    joined = " ".join(result["issues"])
    assert "DSEI mismatch" in joined or "current-prices" in joined
    assert "archive latest wrap" in joined


def test_publish_replay_makes_pages_consistent(tmp_path):
    root = _sandbox(tmp_path)
    before = evaluate(root, expected_date="2026-12-21", expected_dsei=4451.62)
    assert before["ok"] is False

    result = publish(root, FIXTURE, overwrite_wrap=False)
    assert result["after"]["ok"] is True, result["after"]["issues"]

    prices = (root / "current-prices.html").read_text(encoding="utf-8")
    assert "4,451.62" in prices
    assert "4,572.74" not in prices
    assert 'term-sym">CRDB</td>' in prices
    assert "400,000" not in prices
    assert "Monday 21st December 2026 &middot;" in prices
    archive = (root / "market-intelligence-archive.html").read_text(encoding="utf-8")
    assert "/dse-wrap-2026-12-21" in archive
    home = (root / "index.html").read_text(encoding="utf-8")
    assert 'data-to="4451.62"' in home
    wrap = (root / "dse-wrap-2026-12-21.html").read_text(encoding="utf-8")
    assert "Daily DSE Wrap | Monday, 21st December 2026" in wrap
    assert "4,451.62" in wrap
    mi = (root / "market-intelligence.html").read_text(encoding="utf-8")
    assert ">>>" not in mi


def test_dry_run_does_not_write(tmp_path):
    root = _sandbox(tmp_path)
    original = (root / "current-prices.html").read_text(encoding="utf-8")
    publish(root, FIXTURE, dry_run=True)
    assert (root / "current-prices.html").read_text(encoding="utf-8") == original
