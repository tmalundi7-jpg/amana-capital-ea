#!/usr/bin/env python3
"""Build a structured daily JSON payload from already-published wrap HTML.

Used to create a replay fixture from the last published session. This does
not invent market figures: every number is read from files already in the repo.
"""
from __future__ import annotations

import argparse
import json
import re
from html import unescape
from pathlib import Path


def _text(html: str) -> str:
    html = re.sub(r"<br\s*/?>", "\n", html, flags=re.I)
    html = re.sub(r"</p>", "\n\n", html, flags=re.I)
    html = re.sub(r"<[^>]+>", "", html)
    return unescape(re.sub(r"[ \t]+\n", "\n", html)).strip()


def _num(value: str) -> float:
    cleaned = (
        value.replace(",", "")
        .replace("−", "-")
        .replace("%", "")
        .replace("TZS", "")
        .strip()
    )
    return float(cleaned)


def extract_wrap(path: Path) -> dict:
    html = path.read_text(encoding="utf-8")
    date_match = re.search(r"dse-wrap-(\d{4}-\d{2}-\d{2})", path.name)
    if not date_match:
        raise SystemExit(f"Cannot infer trade date from {path.name}")
    trade_date = date_match.group(1)

    title = re.search(r"<title>(.*?)</title>", html, re.S)
    display = ""
    if title:
        m = re.search(r"Daily DSE Wrap \| ([^|]+)", unescape(title.group(1)))
        if m:
            display = m.group(1).strip()

    headline = ""
    hm = re.search(
        r'<div class="dse-header-box".*?<p[^>]*>(.*?)</p>',
        html,
        re.S,
    )
    if hm:
        headline = _text(hm.group(1))

    lead = ""
    lm = re.search(
        r'</div>\s*<p>(The Dar es Salaam Stock Exchange.*?)</p>',
        html,
        re.S,
    )
    if lm:
        lead = _text(lm.group(1))

    stocks = []
    movers = re.search(r"2\. Top Movers</h2>(.*?)<h2", html, re.S)
    movers_html = movers.group(1) if movers else html
    for row in re.finditer(
        r"<tr[^>]*>\s*<td[^>]*><strong[^>]*>([^<]+)</strong></td>"
        r"\s*<td[^>]*>([^<]+)</td>"
        r"\s*<td[^>]*>([^<]+)</td>"
        r"\s*<td[^>]*>([^<]+)</td>",
        movers_html,
    ):
        ticker, close, change, volume = (unescape(x).strip() for x in row.groups())
        if ticker in {"Metric", "Ticker", "Counter"}:
            continue
        if not re.match(r"^[A-Z0-9 \-]+$", ticker):
            continue
        vol_raw = volume.replace(",", "")
        no_trades = vol_raw.lower() in {"no trades", "-", ""}
        stocks.append(
            {
                "ticker": ticker,
                "close": _num(close),
                "change_pct": _num(change.replace("+", "").replace("−", "-")),
                "volume": 0 if no_trades else int(float(vol_raw)),
                "traded": not no_trades,
            }
        )

    def snap(metric: str) -> tuple[str, str, str] | None:
        pat = (
            rf"<strong[^>]*>{re.escape(metric)}</strong></td>"
            rf"\s*<td[^>]*>(.*?)</td>\s*<td[^>]*>(.*?)</td>\s*<td[^>]*>(.*?)</td>"
        )
        m = re.search(pat, html, re.S)
        if not m:
            return None
        return tuple(_text(x) for x in m.groups())

    dsei_row = snap("DSEI")
    tsi_row = snap("TSI")
    turnover_row = snap("Equity Turnover")
    shares_row = snap("Shares Traded")
    deals_row = snap("Deals")
    bond_row = snap("Bond Turnover")
    etf_row = snap("ETF Turnover")
    fb_row = snap("Foreign Buying")
    fs_row = snap("Foreign Selling")

    def last_number(cell: str) -> float:
        nums = re.findall(r"-?\d[\d,]*\.?\d*", cell.replace("−", "-"))
        if not nums:
            raise ValueError(cell)
        return _num(nums[-1] if "bn" not in cell.lower() else nums[0])

    dsei = last_number(dsei_row[1]) if dsei_row else None
    dsei_prev = last_number(dsei_row[0]) if dsei_row else None
    tsi = last_number(tsi_row[1]) if tsi_row else None
    tsi_prev = last_number(tsi_row[0]) if tsi_row else None

    def signed_pts(cell: str) -> float:
        m = re.search(r"([+\-−]?\d[\d,]*\.?\d*)\s*pts", cell.replace("−", "-"))
        return _num(m.group(1)) if m else 0.0

    def signed_pct(cell: str) -> float:
        m = re.search(r"\(([+\-−]?\d[\d,]*\.?\d*)%\)", cell.replace("−", "-"))
        return _num(m.group(1)) if m else 0.0

    sections = {}
    for key, heading in [
        ("in_focus", r"3\. In Focus:[^<]*"),
        ("bonds", r"4\. Bond Market:[^<]*"),
        ("outlook", r"5\. Strategic Outlook:[^<]*"),
        ("approach", r"6\. Professional Approach:[^<]*"),
        ("framework", r"7\. Considerations for a Multi-Year Framework"),
    ]:
        m = re.search(rf"<h2[^>]*>{heading}</h2>(.*?)(?:<h2|<div class=\"\" style=\"background:)", html, re.S)
        if key == "framework":
            m = re.search(
                r"Considerations for a Multi-Year Framework</h3>\s*<p>(.*?)</p>",
                html,
                re.S,
            )
            sections[key] = _text(m.group(1)) if m else ""
        else:
            sections[key] = _text(m.group(1)) if m else ""

    in_focus_title = ""
    im = re.search(r"<h2[^>]*>3\. In Focus: ([^<]+)</h2>", html)
    if im:
        in_focus_title = unescape(im.group(1)).strip()

    bonds_title = ""
    bm = re.search(r"<h2[^>]*>4\. Bond Market: ([^<]+)</h2>", html)
    if bm:
        bonds_title = unescape(bm.group(1)).strip()

    payload = {
        "date": trade_date,
        "display_date": display,
        "headline": headline,
        "lead": lead,
        "dsei": dsei,
        "dsei_prev": dsei_prev,
        "dsei_change": signed_pts(dsei_row[2]) if dsei_row else None,
        "dsei_change_pct": signed_pct(dsei_row[2]) if dsei_row else None,
        "tsi": tsi,
        "tsi_prev": tsi_prev,
        "tsi_change": signed_pts(tsi_row[2]) if tsi_row else None,
        "tsi_change_pct": signed_pct(tsi_row[2]) if tsi_row else None,
        "equity_turnover_bn": last_number(turnover_row[1]) if turnover_row else None,
        "turnover_note": turnover_row[1] if turnover_row else "",
        "turnover_change_pct": None,
        "shares_traded": int(last_number(shares_row[1])) if shares_row else None,
        "deals": int(last_number(deals_row[1])) if deals_row else None,
        "bond_turnover_bn": last_number(bond_row[1]) if bond_row else None,
        "etf_turnover_m": last_number(etf_row[1]) if etf_row else None,
        "foreign_buy_pct": last_number(fb_row[1]) if fb_row else None,
        "foreign_sell_pct": last_number(fs_row[1]) if fs_row else None,
        "previous_session_label": dsei_row[0] and "previous session",
        "snapshot_prev_label": None,
        "in_focus": {"title": in_focus_title, "text": sections.get("in_focus", "")},
        "bonds": {"title": bonds_title, "text": sections.get("bonds", "")},
        "outlook": sections.get("outlook", ""),
        "approach": sections.get("approach", ""),
        "framework": sections.get("framework", ""),
        "stocks": stocks,
        "block_trades": [],
        "source": str(path.name),
        "replay_of_published_session": True,
    }

    tm = re.search(r"([+\-−]?\d[\d,]*\.?\d*)%", (turnover_row[2] if turnover_row else "").replace("−", "-"))
    if tm:
        payload["turnover_change_pct"] = _num(tm.group(1))

    header_cells = re.search(
        r"<th[^>]*>Metric</th><th[^>]*>(.*?)</th><th[^>]*>(.*?)</th>",
        html,
    )
    if header_cells:
        payload["previous_session_label"] = _text(header_cells.group(1))
        payload["session_label"] = _text(header_cells.group(2))

    return payload


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("wrap")
    parser.add_argument("-o", "--output", required=True)
    args = parser.parse_args()
    payload = extract_wrap(Path(args.wrap))
    prices_path = Path(args.wrap).resolve().parent / "current-prices.html"
    if prices_path.exists():
        payload["stocks"] = merge_prices_table(payload["stocks"], prices_path)
    Path(args.output).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {args.output} with {len(payload['stocks'])} counters")


def merge_prices_table(stocks: list[dict], prices_path: Path) -> list[dict]:
    """Fill counters omitted from the wrap movers table, using the prices board."""
    html = prices_path.read_text(encoding="utf-8")
    by_ticker = {s["ticker"]: s for s in stocks}
    for row in re.finditer(
        r'<td class="term-sym">([^<]+)</td><td class="r">([^<]+)</td>'
        r'<td class="r"><span class="[^"]+">([^<]+)</span></td>'
        r'<td class="r">([^<]+)</td><td class="r">([^<]+)</td>',
        html,
    ):
        ticker, close, change, volume, turnover = (unescape(x).strip() for x in row.groups())
        parsed_turnover = None
        if turnover.endswith("bn"):
            parsed_turnover = _num(turnover[:-2]) * 1_000_000_000
        elif turnover.endswith("m"):
            parsed_turnover = _num(turnover[:-1]) * 1_000_000
        elif turnover.endswith("k"):
            parsed_turnover = _num(turnover[:-1]) * 1_000
        if ticker in by_ticker:
            if parsed_turnover is not None:
                by_ticker[ticker]["turnover"] = parsed_turnover
            continue
        by_ticker[ticker] = {
            "ticker": ticker,
            "close": _num(close),
            "change_pct": _num(change.replace("+", "").replace("−", "-").replace("%", "")),
            "volume": int(_num(volume)),
            "traded": True,
            "turnover": parsed_turnover,
        }
    return list(by_ticker.values())


if __name__ == "__main__":
    main()
