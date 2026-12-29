"""Derive movers, breadth, and price-table rows from the daily payload."""
from __future__ import annotations

from typing import Any

from pipeline.formatters import compact_turnover


BANDS = {
    "TBL": 2.0,
    "TCC": 2.0,
    "DCB": 15.0,
    "MBP": 15.0,
    "MCB": 15.0,
    "NMG": 15.0,
    "MKCB": 15.0,
    "MUCOBA": 15.0,
    "PAL": 15.0,
    "SWIS": 15.0,
    "TOL": 15.0,
    "TTP": 15.0,
    "YETU": 15.0,
    "KA": 15.0,
    "JATU": 15.0,
    "JHL": 15.0,
    "SWALA": 15.0,
    "USL": 15.0,
    "EABL": 15.0,
}


def enrich_stocks(data: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for raw in data["stocks"]:
        close = float(raw["close"])
        if raw.get("change_pct") is not None:
            change = float(raw["change_pct"])
        elif raw.get("prev_close"):
            prev = float(raw["prev_close"])
            change = ((close - prev) / prev) * 100 if prev else 0.0
        elif raw.get("open"):
            opened = float(raw["open"])
            change = ((close - opened) / opened) * 100 if opened else 0.0
        else:
            change = 0.0
        volume = raw.get("volume") or 0
        try:
            volume_n = int(str(volume).replace(",", "") or 0)
        except ValueError:
            volume_n = 0
        traded = raw.get("traded")
        if traded is None:
            traded = volume_n > 0
        if raw.get("turnover") not in (None, ""):
            turnover = float(raw["turnover"])
        else:
            turnover = volume_n * close
        rows.append(
            {
                "ticker": raw["ticker"],
                "close": close,
                "change_pct": change,
                "volume": volume_n,
                "traded": bool(traded),
                "turnover": turnover,
                "turnover_compact": compact_turnover(turnover) if volume_n else "—",
                "market_cap": raw.get("market_cap"),
            }
        )
    return rows


def ranked_movers(stocks: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    gainers = sorted(
        [s for s in stocks if s["change_pct"] > 0],
        key=lambda s: s["change_pct"],
        reverse=True,
    )
    losers = sorted(
        [s for s in stocks if s["change_pct"] < 0],
        key=lambda s: s["change_pct"],
    )
    return gainers, losers


def traded_rows(stocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    traded = [s for s in stocks if s["traded"] and "ETF" not in s["ticker"]]
    return sorted(traded, key=lambda s: s["ticker"])


def untraded_tickers(stocks: list[dict[str, Any]]) -> list[str]:
    names = [
        s["ticker"]
        for s in stocks
        if not s["traded"] and "ETF" not in s["ticker"]
    ]
    return sorted(names)


def breadth(stocks: list[dict[str, Any]]) -> tuple[int, int, int]:
    up = sum(1 for s in stocks if s["change_pct"] > 0)
    down = sum(1 for s in stocks if s["change_pct"] < 0)
    flat = sum(1 for s in stocks if s["change_pct"] == 0)
    return up, down, flat


def band_for(ticker: str) -> float:
    return BANDS.get(ticker, 5.0)


def band_limits(close: float, band: float) -> tuple[float, float]:
    delta = close * (band / 100.0)
    return round(close + delta, 2), round(close - delta, 2)
