"""Generate a Daily DSE Wrap page that follows the locked wrap layout."""
from __future__ import annotations

from pathlib import Path

from pipeline.compute import band_for, band_limits, breadth, ranked_movers
from pipeline.formatters import (
    MINUS,
    fmt_index,
    fmt_int,
    fmt_pct,
    fmt_pts,
    html_escape,
    next_weekday,
    parse_iso,
)
from pipeline.io_utils import latest_wrap, read, write


DISCLAIMER = (
    "For general informational and educational purposes only; not financial, legal, or tax advice. "
    "All investment decisions are solely your responsibility. Capital is at risk, and past performance "
    "does not guarantee future results. Amana Capital East Africa Limited registration under Capital "
    "Markets and Securities Authority (CMSA), Tanzania is pending. Registration does not imply CMSA endorsement."
)


def _paragraphs(text: str) -> str:
    chunks = [c.strip() for c in (text or "").replace("\r", "").split("\n\n") if c.strip() and c.strip() != "---"]
    if not chunks:
        return ""
    return "\n".join(f"<p>{html_escape(chunk).replace(chr(10), '<br>')}</p>" for chunk in chunks)


def _change_cell(value: float) -> str:
    color = "var(--gain)" if value > 0 else ("var(--loss)" if value < 0 else "#000")
    label = fmt_pct(value).replace("-", MINUS)
    return f'<td style="padding: 1rem; color: {color}; font-weight: 600;">{label}</td>'


def _row(cells: list[str], shade: bool) -> str:
    bg = ' style="background-color: #FEF9F0;"' if shade else ""
    return f"<tr{bg}>{''.join(cells)}</tr>"


def render_wrap(data: dict, stocks: list[dict], donor_html: str) -> str:
    gainers, losers = ranked_movers(stocks)
    up, down, flat = breadth(stocks)
    trade = parse_iso(data["date"])
    nxt = next_weekday(data["date"])
    prev_label = data.get("previous_session_label") or "Previous session"
    session_label = data.get("session_label") or trade.strftime("%A %-d %b")
    dsei_chg = float(data.get("dsei_change") or 0)
    tsi_chg = float(data.get("tsi_change") or 0)
    dsei_pct = float(data.get("dsei_change_pct") or 0)
    tsi_pct = float(data.get("tsi_change_pct") or 0)

    snapshot_rows = [
        ("DSEI", fmt_index(float(data.get("dsei_prev") or 0)), fmt_index(float(data["dsei"])), f"{fmt_pts(dsei_chg).replace('-', MINUS)} pts ({fmt_pct(dsei_pct).replace('-', MINUS)})"),
        ("TSI", fmt_index(float(data.get("tsi_prev") or 0)), fmt_index(float(data["tsi"])), f"{fmt_pts(tsi_chg).replace('-', MINUS)} pts ({fmt_pct(tsi_pct).replace('-', MINUS)})"),
        ("Equity Turnover", "—", f'TZS {data["equity_turnover_bn"]} bn', fmt_pct(float(data.get("turnover_change_pct") or 0), 1).replace("-", MINUS)),
        ("Shares Traded", "—", fmt_int(data.get("shares_traded") or 0), ""),
        ("Deals", "—", fmt_int(data.get("deals") or 0), ""),
        ("Bond Turnover", "—", f'TZS {data.get("bond_turnover_bn", "—")} bn', ""),
        ("ETF Turnover", "—", f'TZS {data.get("etf_turnover_m", "—")}m', ""),
        ("Foreign Buying", "—", f'{data.get("foreign_buy_pct", "—")}%', ""),
        ("Foreign Selling", "—", f'{data.get("foreign_sell_pct", "—")}%', ""),
        ("Counters up / down / flat", "—", f"{up} / {down} / {flat}", ""),
    ]
    snap_html = []
    for i, (metric, prev, cur, chg) in enumerate(snapshot_rows):
        snap_html.append(
            _row(
                [
                    f'<td style="padding: 1rem; font-weight: 600;"><strong style="color: #000;">{html_escape(metric)}</strong></td>',
                    f'<td style="padding: 1rem;">{html_escape(prev)}</td>',
                    f'<td style="padding: 1rem;">{html_escape(cur)}</td>',
                    f'<td style="padding: 1rem; font-weight: 600;">{html_escape(chg)}</td>',
                ],
                i % 2 == 1,
            )
        )

    movers_sorted = sorted(stocks, key=lambda s: s["change_pct"], reverse=True)
    mover_html = []
    for i, stock in enumerate(movers_sorted):
        vol = "No trades" if not stock["traded"] else fmt_int(stock["volume"])
        mover_html.append(
            _row(
                [
                    f'<td style="padding: 1rem; font-weight: 600;"><strong style="color: #000;">{html_escape(stock["ticker"])}</strong></td>',
                    f'<td style="padding: 1rem;">{fmt_int(stock["close"]) if float(stock["close"]).is_integer() else stock["close"]}</td>',
                    _change_cell(stock["change_pct"]),
                    f'<td style="padding: 1rem; font-weight: 600;">{vol}</td>',
                ],
                i % 2 == 1,
            )
        )

    featured = ["CRDB", "NMB", "VODA", "TBL", "TCC", "DCB"]
    by_ticker = {s["ticker"]: s for s in stocks}
    band_html = []
    for i, ticker in enumerate(featured):
        stock = by_ticker.get(ticker)
        if not stock:
            continue
        band = band_for(ticker)
        upper, lower = band_limits(stock["close"], band)
        band_html.append(
            _row(
                [
                    f'<td style="padding: 1rem; font-weight: 600;"><strong style="color: #000;">{ticker}{"¹" if band == 15 else ""}</strong></td>',
                    f'<td style="padding: 1rem;">{fmt_int(stock["close"])}</td>',
                    f'<td style="padding: 1rem;">{band:.0f}%</td>',
                    f'<td style="padding: 1rem; font-weight: 600;">{upper:,.2f}</td>',
                    f'<td style="padding: 1rem; font-weight: 600;">{lower:,.2f}</td>',
                ],
                i % 2 == 1,
            )
        )

    gainer_line = ", ".join(
        f'{s["ticker"]} ({fmt_pct(s["change_pct"]).replace("-", MINUS)}{", no trades" if not s["traded"] else ""})'
        for s in gainers[:3]
    )
    loser_line = ", ".join(
        f'{s["ticker"]} ({fmt_pct(s["change_pct"]).replace("-", MINUS)})' for s in losers[:3]
    )

    body = f"""
<div class="dse-header-box" style="background-color: #FEF9F0 !important; border: 1px solid rgba(200, 150, 46, 0.3); border-radius: 8px; padding: 1.5rem; margin-bottom: 2rem; display: flex; flex-direction: column; gap: 0.5rem; box-shadow: 0 4px 15px rgba(0,0,0,0.05);">
<h1 style="margin-top: 0; color: #0A1628 !important; font-size: 2.2rem; margin-bottom: 0.5rem;">Daily DSE Wrap | {html_escape(data["display_date"])}</h1>
<p style="font-size: 1.1rem; color: rgba(10,22,40,0.80); margin-bottom: 0; font-weight: 600;">{html_escape(data.get("headline") or "")}</p>
</div>
{_paragraphs(data.get("lead") or "")}
<h2 style="color: var(--navy); margin-top: 2.5rem; margin-bottom: 1.5rem;">1. Market Snapshot</h2>
<p style="font-size: 0.85rem; color: rgba(10,22,40,0.65); margin-bottom: 1rem; font-style: italic;">DSEI = DSE All Share Index; TSI = Tanzania Share Index; ETF = exchange-traded fund; TZS = Tanzanian shillings.</p>
<div class="table-responsive" style="overflow-x: auto; margin-bottom: 1rem;">
<table class="data-table" style="width: 100%; border-collapse: collapse;">
<thead>
<tr style="background: linear-gradient(135deg, #FAF4E5 0%, #FEF9F0 50%, #F5E8C8 100%); color: #0A1628; border-bottom: 2px solid rgba(200, 150, 46, 0.35); text-align: left;">
<th style="padding: 1rem;">Metric</th><th style="padding: 1rem;">{html_escape(prev_label)}</th><th style="padding: 1rem;">{html_escape(session_label)}</th><th style="padding: 1rem;">Change</th>
</tr>
</thead>
<tbody>
{''.join(snap_html)}
</tbody>
</table>
</div>
<h2 style="color: var(--navy); margin-top: 2.5rem; margin-bottom: 1.5rem;">2. Top Movers</h2>
<div class="table-responsive" style="overflow-x: auto; margin-bottom: 1rem;">
<table class="data-table" style="width: 100%; border-collapse: collapse;">
<thead>
<tr style="background: linear-gradient(135deg, #FAF4E5 0%, #FEF9F0 50%, #F5E8C8 100%); color: #0A1628; border-bottom: 2px solid rgba(200, 150, 46, 0.35); text-align: left;">
<th style="padding: 1rem;">Ticker</th><th style="padding: 1rem;">Closing Price (TZS)</th><th style="padding: 1rem;">Change</th><th style="padding: 1rem;">Volume</th>
</tr>
</thead>
<tbody>
{''.join(mover_html)}
</tbody>
</table>
</div>
<p>Gainers: {html_escape(gainer_line)}.<br>Losers: {html_escape(loser_line)}.</p>
<h2 style="color: var(--navy); margin-top: 2.5rem; margin-bottom: 1.5rem;">3. In Focus: {html_escape((data.get("in_focus") or {}).get("title") or "")}</h2>
{_paragraphs((data.get("in_focus") or {}).get("text") or "")}
<p>{html_escape(trade.strftime("%A"))}'s closes set {nxt.strftime("%A")}'s trading bands. The table below shows the allowed range for widely held stocks on {nxt.strftime("%A")} {nxt.day} {nxt.strftime("%B")}:</p>
<div class="table-responsive" style="overflow-x: auto; margin-bottom: 1rem;">
<table class="data-table" style="width: 100%; border-collapse: collapse;">
<thead>
<tr style="background: linear-gradient(135deg, #FAF4E5 0%, #FEF9F0 50%, #F5E8C8 100%); color: #0A1628; border-bottom: 2px solid rgba(200, 150, 46, 0.35); text-align: left;">
<th style="padding: 1rem;">Counter</th><th style="padding: 1rem;">{html_escape(trade.strftime("%A"))} Close (TZS)</th><th style="padding: 1rem;">Band</th><th style="padding: 1rem;">{html_escape(nxt.strftime("%A"))} Upper Limit (TZS)</th><th style="padding: 1rem;">{html_escape(nxt.strftime("%A"))} Lower Limit (TZS)</th>
</tr>
</thead>
<tbody>
{''.join(band_html)}
</tbody>
</table>
</div>
<p style="font-size: 0.85rem; color: rgba(10,22,40,0.7); margin-top: 0.5rem;"><em>¹ Smaller counters trade under a wider 15% band. Note that very large companies with fewer shares in issue, such as TBL and TCC, trade under a tighter 2% band — always confirm the applicable band with your broker or the DSE before placing an order.</em></p>
<h2 style="color: var(--navy); margin-top: 2.5rem; margin-bottom: 1.5rem;">4. Bond Market: {html_escape((data.get("bonds") or {}).get("title") or "")}</h2>
{_paragraphs((data.get("bonds") or {}).get("text") or "")}
<h2 style="color: var(--navy); margin-top: 2.5rem; margin-bottom: 1.5rem;">5. Strategic Outlook: What to Anticipate</h2>
{_paragraphs(data.get("outlook") or "")}
<h2 style="color: var(--navy); margin-top: 2.5rem; margin-bottom: 1.5rem;">6. Professional Approach: How to Use This Intelligence</h2>
{_paragraphs(data.get("approach") or "")}
<div class="" style="background: #FEF9F0; border-left: 4px solid var(--gold); padding: 2rem; border-radius: 4px; margin-top: 3rem;">
<h3 style="color: #0A1628 !important; margin-top: 0; font-size: 1.4rem; margin-bottom: 1.5rem;">7. Considerations for a Multi-Year Framework</h3>
<p>{html_escape(data.get("framework") or "")}</p>
</div>
<p style="font-size:.8rem;color:rgba(250,246,238,.5);margin-top:2rem;padding-top:1rem;border-top:1px solid rgba(255,255,255,.1);">
  <strong>Disclaimer:</strong> {DISCLAIMER}
</p>
"""

    html = donor_html
    html = _replace_title(html, data)
    start = html.find('<div class="dse-header-box"')
    end = html.find('<p style="font-size:.8rem;color:rgba(250,246,238,.5)')
    if start == -1 or end == -1:
        raise RuntimeError("Wrap donor is missing the locked header or disclaimer hook")
    html = html[:start] + body.strip() + "\n\n" + html[end:]
    return html


def _replace_title(html: str, data: dict) -> str:
    import re

    html = re.sub(
        r"<title>.*?</title>",
        f'<title>Daily DSE Wrap | {html_escape(data["display_date"])} | Amana Capital East Africa</title>',
        html,
        count=1,
        flags=re.S,
    )
    html = re.sub(
        r'(<link href="https://www.amana-capital-ea.co.tz/)dse-wrap-[0-9-]+\.html(" rel="canonical"/>)',
        rf'\1dse-wrap-{data["date"]}.html\2',
        html,
        count=1,
    )
    html = re.sub(
        r'(Read our daily Dar es Salaam Stock Exchange \(DSE\) wrap for )[^.]+\.',
        rf'\1{html_escape(data["display_date"])}.',
        html,
        count=1,
    )
    return html


def write_wrap(root: Path, data: dict, stocks: list[dict], overwrite: bool = False) -> Path:
    target = root / f'dse-wrap-{data["date"]}.html'
    if target.exists() and not overwrite and data.get("replay_of_published_session"):
        return target
    donor = target if target.exists() else latest_wrap(root)
    if donor is None:
        raise RuntimeError("No existing wrap page available as a layout donor")
    html = render_wrap(data, stocks, read(donor))
    write(target, html)
    return target
