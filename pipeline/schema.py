"""Validate the daily JSON payload before any HTML is written."""
from __future__ import annotations

from typing import Any


REQUIRED = (
    "date",
    "display_date",
    "dsei",
    "tsi",
    "equity_turnover_bn",
    "stocks",
)


class PayloadError(ValueError):
    pass


def validate_payload(data: dict[str, Any]) -> dict[str, Any]:
    missing = [key for key in REQUIRED if data.get(key) in (None, "", [])]
    if missing:
        raise PayloadError(f"daily payload missing required fields: {', '.join(missing)}")
    if not isinstance(data["stocks"], list) or not data["stocks"]:
        raise PayloadError("daily payload needs a non-empty stocks list")
    for i, stock in enumerate(data["stocks"]):
        for field in ("ticker", "close"):
            if field not in stock:
                raise PayloadError(f"stocks[{i}] missing {field}")
        if "change_pct" not in stock and "prev_close" not in stock and "open" not in stock:
            raise PayloadError(
                f"stocks[{i}] ({stock.get('ticker')}) needs change_pct, prev_close, or open"
            )
    return data
