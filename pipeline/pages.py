"""Update the live HTML surfaces from a validated daily payload."""
from __future__ import annotations

import re
from pathlib import Path

from pipeline.compute import enrich_stocks, ranked_movers, traded_rows, untraded_tickers
from pipeline.formatters import (
    MINUS,
    archive_date,
    direction_class,
    fmt_index,
    fmt_int,
    fmt_pct,
    fmt_pts,
    html_escape,
    long_as_of,
    mi_session_label,
    prices_as_of,
)
from pipeline.io_utils import read, replace_once, write


def _delta_html(value: float, suffix: str) -> str:
    cls = "down" if value < 0 else "up"
    entity = "&minus;" if value < 0 else "+"
    return f'<div class="snap-delta {cls}">{entity}{abs(value):,.2f} {suffix}</div>'


def update_homepage(root: Path, data: dict, stocks: list[dict]) -> None:
    path = root / "index.html"
    html = read(path)
    gainers, losers = ranked_movers(stocks)
    dsei_chg = float(data.get("dsei_change") or 0)
    tsi_chg = float(data.get("tsi_change") or 0)
    turnover_chg = float(data.get("turnover_change_pct") or 0)
    as_of = long_as_of(data["date"])

    html = replace_once(
        html,
        r'(<span style="color:var\(--gold\)">As of )[^<]+(</span>)',
        rf"\g<1>{as_of}.\2",
        "homepage as-of date",
    )
    html = replace_once(
        html,
        r'(<div class="snap-name">DSE All Share Index</div>\s*<div class="snap-val"><span class="count" data-to=")[^"]+(" data-dec="2">)[^<]*(</span></div>\s*)<div class="snap-delta [^"]+">.*?</div>',
        rf'\g<1>{data["dsei"]}\g<2>0\g<3>{_delta_html(dsei_chg, "pts on the day")}',
        "homepage DSEI card",
    )
    html = replace_once(
        html,
        r'(<div class="snap-name">Tanzania Share Index</div>\s*<div class="snap-val"><span class="count" data-to=")[^"]+(" data-dec="2">)[^<]*(</span></div>\s*)<div class="snap-delta [^"]+">.*?</div>',
        rf'\g<1>{data["tsi"]}\g<2>0\g<3>{_delta_html(tsi_chg, "pts on the day")}',
        "homepage TSI card",
    )
    t_cls = "down" if turnover_chg < 0 else "up"
    t_entity = "&minus;" if turnover_chg < 0 else "+"
    html = replace_once(
        html,
        r'(<div class="snap-name">Equity Turnover</div>\s*<div class="snap-val"><span style="font-size:1.6rem;vertical-align:.5rem">TZS&nbsp;</span><span class="count" data-to=")[^"]+(" data-dec="2">)[^<]*(</span><span style="font-size:1.6rem">&nbsp;bn</span></div>\s*)<div class="snap-delta [^"]+">.*?</div>',
        rf'\g<1>{data["equity_turnover_bn"]}\g<2>0\g<3><div class="snap-delta {t_cls}">{t_entity}{abs(turnover_chg):.1f}% vs previous session</div>',
        "homepage turnover card",
    )

    def mover_block(title: str, rows: list[dict], positive: bool) -> str:
        items = []
        for row in rows[:3]:
            chip = "up" if positive else "down"
            pct = fmt_pct(row["change_pct"])
            if not positive:
                pct = pct.replace("-", "&minus;").replace(MINUS, "&minus;")
            items.append(
                f'<div class="mover-row"><span class="sym">{html_escape(row["ticker"])}</span>'
                f'<span class="chip {chip}">{pct}</span></div>'
            )
        return (
            f'<div class="mover-card rv">\n'
            f'        <div class="snap-name" style="margin-bottom:.6rem">{title}</div>\n        '
            + "\n        ".join(items)
            + "\n      </div>"
        )

    html = replace_once(
        html,
        r'<div class="mover-card rv">\s*<div class="snap-name" style="margin-bottom:.6rem">Top Gainers</div>.*?</div>\s*<div class="mover-card rv">\s*<div class="snap-name" style="margin-bottom:.6rem">Top Losers</div>.*?</div>',
        mover_block("Top Gainers", gainers, True) + "\n      " + mover_block("Top Losers", losers, False),
        "homepage movers",
    )

    headline = html_escape(data.get("headline") or data.get("in_focus", {}).get("title") or "Daily DSE Wrap")
    lead = html_escape(data.get("lead") or data.get("in_focus", {}).get("text") or "")
    top_gainer = gainers[0] if gainers else None
    gainer_label = (
        f'{top_gainer["ticker"]} {fmt_pct(top_gainer["change_pct"])}' if top_gainer else "—"
    )
    dsei_pct = float(data.get("dsei_change_pct") or 0)
    html = replace_once(
        html,
        r'<div class="date">Daily DSE Wrap · [^<]+</div>',
        f'<div class="date">Daily DSE Wrap · {html_escape(data["display_date"])}</div>',
        "homepage teaser date",
    )
    html = replace_once(
        html,
        r'(<h3 style="color:#0A1628!important;">).*?(</h3>)',
        rf"\g<1>{headline}\g<2>",
        "homepage teaser headline",
    )
    html = replace_once(
        html,
        r'(<p style="color:rgba\(10,22,40,.80\)!important;">).*?(</p>\s*<div class="wt-stats">)',
        rf"\g<1>{lead}\g<2>",
        "homepage teaser body",
    )
    html = replace_once(
        html,
        r'<div class="wt-stats">.*?</div>\s*<a href="/dse-wrap-[^"]+" class="btn btn-gold">Read the Full Wrap</a>',
        (
            '<div class="wt-stats">\n'
            f'          <div><span>DSEI</span><strong>{fmt_index(float(data["dsei"]))}</strong></div>\n'
            f'          <div><span>Turnover</span><strong>TZS {data["equity_turnover_bn"]}bn</strong></div>\n'
            f'          <div><span>Top Gainer</span><strong>{html_escape(gainer_label)}</strong></div>\n'
            "        </div>\n"
            f'        <a href="/dse-wrap-{data["date"]}" class="btn btn-gold">Read the Full Wrap</a>'
        ),
        "homepage teaser stats",
    )
    pct_label = fmt_pct(dsei_pct).replace("-", "&minus;").replace(MINUS, "&minus;")
    html = replace_once(
        html,
        r'<div class="wt-side">\s*<div><div class="big">.*?</div><div class="cap">DSEI day move</div></div>',
        f'<div class="wt-side">\n        <div><div class="big">{pct_label}</div><div class="cap">DSEI day move</div></div>',
        "homepage DSEI day move",
    )

    ticker_items = [
        f"['DSEI','{fmt_index(float(data['dsei']))}','{fmt_pts(dsei_chg)}','{'down' if dsei_chg < 0 else 'up'}']",
        f"['TSI','{fmt_index(float(data['tsi']))}','{fmt_pts(tsi_chg)}','{'down' if tsi_chg < 0 else 'up'}']",
    ]
    for row in gainers[:3]:
        ticker_items.append(f"['{row['ticker']}','{fmt_pct(row['change_pct'])}','','up']")
    for row in losers[:3]:
        ticker_items.append(
            f"['{row['ticker']}','{fmt_pct(row['change_pct']).replace('-', MINUS)}','','down']"
        )
    t_sign = MINUS if turnover_chg < 0 else "+"
    ticker_items.append(
        f"['Turnover','TZS {data['equity_turnover_bn']}bn','{t_sign}{abs(turnover_chg):.1f}%','{'down' if turnover_chg < 0 else 'up'}']"
    )
    html = replace_once(
        html,
        r"// ---- market ticker \(.*?\) ----\s*\(function\(\)\{\s*var items = \[.*?\];",
        "// ---- market ticker ("
        + data["date"]
        + " figures) ----\n(function(){\n  var items = [\n    "
        + ",".join(ticker_items[:2])
        + ",\n    "
        + ",".join(ticker_items[2:-1])
        + ",\n    "
        + ticker_items[-1]
        + "\n  ];",
        "homepage ticker",
        flags=re.S,
    )
    write(path, html)


def update_current_prices(root: Path, data: dict, stocks: list[dict]) -> None:
    path = root / "current-prices.html"
    html = read(path)
    dsei_chg = float(data.get("dsei_change") or 0)
    dsei_pct = float(data.get("dsei_change_pct") or 0)
    tsi_chg = float(data.get("tsi_change") or 0)
    tsi_pct = float(data.get("tsi_change_pct") or 0)
    turnover_chg = float(data.get("turnover_change_pct") or 0)
    deals = int(data.get("deals") or 0)

    html = replace_once(
        html,
        r"End-of-Day, .*?(?= &middot;| ·)",
        prices_as_of(data["date"]),
        "prices as-of date",
        flags=0,
    )

    def cell(label: str, value: str, delta: str, down: bool) -> str:
        cls = "term-down" if down else "term-up"
        return (
            f'<div class="term-cell"><div class="k">{label}</div>'
            f'<div class="v">{value}</div><div class="d {cls}">{delta}</div></div>'
        )

    board = (
        '<div class="term-board cream-board">\n  '
        + cell(
            "DSEI",
            fmt_index(float(data["dsei"])),
            f"{fmt_pts(dsei_chg).replace('-', '&minus;').replace(MINUS, '&minus;')} ({fmt_pct(dsei_pct).replace('-', '&minus;').replace(MINUS, '&minus;')})",
            dsei_chg < 0,
        )
        + "\n  "
        + cell(
            "TSI",
            fmt_index(float(data["tsi"])),
            f"{fmt_pts(tsi_chg).replace('-', '&minus;').replace(MINUS, '&minus;')} ({fmt_pct(tsi_pct).replace('-', '&minus;').replace(MINUS, '&minus;')})",
            tsi_chg < 0,
        )
        + "\n  "
        + cell(
            "Turnover",
            f"{data['equity_turnover_bn']}bn",
            f"{fmt_pct(turnover_chg, 1).replace('-', '&minus;').replace(MINUS, '&minus;')} vs prev",
            turnover_chg < 0,
        )
        + "\n  "
        + (
            f'<div class="term-cell"><div class="k">Deals</div>'
            f'<div class="v">{fmt_int(deals)}</div>'
            f'<div class="d">end of day</div></div>'
        )
        + "\n</div>"
    )
    html = replace_once(
        html,
        r'<div class="term-board cream-board">.*?</div>\s*(?=<div class="term-sec">Pre-Arranged Board)',
        board + "\n\n\n",
        "prices session board",
    )

    blocks = data.get("block_trades") or []
    if blocks:
        chips = "\n".join(
            f'  <div class="term-block cream-block"><div class="k">{html_escape(b["ticker"])}</div>'
            f'<div class="v">{fmt_int(b["volume"])} <small>shares</small></div></div>'
            for b in blocks
        )
        block_note = ""
    else:
        chips = '  <div class="term-block cream-block"><div class="k">None</div><div class="v">No blocks <small>this session</small></div></div>'
        block_note = (
            '<p class="term-note" style="margin-bottom:0.75rem;">'
            "No block trade was reported for this session, so the headline totals are the everyday board.</p>"
        )
    html = replace_once(
        html,
        r'<div class="term-blocks">.*?</div>\s*(?=<!-- PRICES_TABLE_START -->)',
        f'<div class="term-blocks">\n{chips}\n</div>\n',
        "prices block trades",
    )

    rows = []
    for stock in traded_rows(stocks):
        chg = stock["change_pct"]
        if chg > 0:
            chip = f'<span class="term-up">{fmt_pct(chg)}</span>'
        elif chg < 0:
            chip = f'<span class="term-down">{fmt_pct(chg).replace("-", "&minus;").replace(MINUS, "&minus;")}</span>'
        else:
            chip = '<span class="term-flat">0.0%</span>'
        rows.append(
            "<tr>"
            f'<td class="term-sym">{html_escape(stock["ticker"])}</td>'
            f'<td class="r">{fmt_int(stock["close"]) if float(stock["close"]).is_integer() else stock["close"]}</td>'
            f'<td class="r">{chip}</td>'
            f'<td class="r">{fmt_int(stock["volume"])}</td>'
            f'<td class="r">{stock["turnover_compact"]}</td>'
            "</tr>"
        )
    table = (
        "<!-- PRICES_TABLE_START -->\n"
        '<div class="term-tbl-wrap"><table class="term-table data-table">\n'
        '<thead><tr><th>Ticker</th><th class="r">Last (TZS)</th><th class="r">Chg %</th>'
        '<th class="r">Volume</th><th class="r">Turnover</th></tr></thead>\n'
        "<tbody>\n"
        + "\n".join(rows)
        + "\n</tbody></table></div>\n"
        "<!-- PRICES_TABLE_END -->"
    )
    html = replace_once(
        html,
        r"<!-- PRICES_TABLE_START -->.*?<!-- PRICES_TABLE_END -->",
        table,
        "prices table",
    )
    omitted = ", ".join(untraded_tickers(stocks)) or "none"
    html = replace_once(
        html,
        r"Counters with no trades \([^)]*\) are omitted\.",
        f"Counters with no trades ({omitted}) are omitted.",
        "prices omitted counters",
        flags=0,
    )
    if "<!-- BLOCK_TRADES_START -->" in html and block_note:
        html = replace_once(
            html,
            r"<!-- BLOCK_TRADES_START -->.*?<!-- BLOCK_TRADES_END -->",
            f"<!-- BLOCK_TRADES_START -->\n{block_note}\n<!-- BLOCK_TRADES_END -->",
            "prices block note",
        )
    write(path, html)


def update_market_intelligence(root: Path, data: dict, stocks: list[dict]) -> None:
    path = root / "market-intelligence.html"
    html = read(path)
    gainers, _losers = ranked_movers(stocks)
    top = gainers[0]
    dsei_chg = float(data.get("dsei_change") or 0)
    dsei_pct = float(data.get("dsei_change_pct") or 0)
    tsi_chg = float(data.get("tsi_change") or 0)
    tsi_pct = float(data.get("tsi_change_pct") or 0)
    turnover_chg = float(data.get("turnover_change_pct") or 0)

    html = html.replace("</div>>>\n", "</div>\n")
    html = replace_once(
        html,
        r"Session Board &mdash; [^<]+",
        f"Session Board &mdash; {mi_session_label(data['date'])}",
        "MI session date",
        flags=0,
    )
    html = replace_once(
        html,
        r'<div class="snapshot-value v" id="mi-dsei">.*?</div><div class="d term-[^"]+">.*?</div>',
        (
            f'<div class="snapshot-value v" id="mi-dsei">{fmt_index(float(data["dsei"]))}</div>'
            f'<div class="d {"term-down" if dsei_chg < 0 else "term-up"}">'
            f'{fmt_pts(dsei_chg).replace("-", "&minus;").replace(MINUS, "&minus;")} '
            f'({fmt_pct(dsei_pct).replace("-", "&minus;").replace(MINUS, "&minus;")})</div>'
        ),
        "MI DSEI",
    )
    html = replace_once(
        html,
        r'<div class="snapshot-value v" id="mi-tsi">.*?</div><div class="d term-[^"]+">.*?</div>',
        (
            f'<div class="snapshot-value v" id="mi-tsi">{fmt_index(float(data["tsi"]))}</div>'
            f'<div class="d {"term-down" if tsi_chg < 0 else "term-up"}">'
            f'{fmt_pts(tsi_chg).replace("-", "&minus;").replace(MINUS, "&minus;")} '
            f'({fmt_pct(tsi_pct).replace("-", "&minus;").replace(MINUS, "&minus;")})</div>'
        ),
        "MI TSI",
    )
    html = replace_once(
        html,
        r'<div class="snapshot-value v" id="mi-turnover">.*?</div><div class="d term-[^"]+">.*?</div>',
        (
            f'<div class="snapshot-value v" id="mi-turnover">TZS {data["equity_turnover_bn"]}bn</div>'
            f'<div class="d {"term-down" if turnover_chg < 0 else "term-up"}">'
            f'{fmt_pct(turnover_chg, 1).replace("-", "&minus;").replace(MINUS, "&minus;")} vs prev</div>'
        ),
        "MI turnover",
    )
    html = replace_once(
        html,
        r'<div class="term-cell"><div class="k">Top Gainer</div><div class="v">.*?</div><div class="d term-[^"]+">.*?</div></div>',
        (
            f'<div class="term-cell"><div class="k">Top Gainer</div><div class="v">{html_escape(top["ticker"])}</div>'
            f'<div class="d term-up">{fmt_pct(top["change_pct"])} on the day</div></div>'
        ),
        "MI top gainer",
    )

    excerpt = html_escape((data.get("lead") or "")[:700])
    preview = (
        f'<a class="term-arc-row" href="/dse-wrap-{data["date"]}">\n'
        f'<span class="term-arc-date">{archive_date(data["date"]).upper()}</span>\n'
        f'<span><span class="term-badge">Equities</span>'
        f'<h3>Daily DSE Wrap | {html_escape(data["display_date"])}</h3>'
        f"<p>{excerpt}</p></span>\n"
        f'<span class="term-arc-go">&rarr;</span>\n'
        f"</a>"
    )
    html = replace_once(
        html,
        r'<a class="term-arc-row" href="/dse-wrap-[^"]+">.*?</a>',
        preview,
        "MI wrap preview",
    )
    write(path, html)


def update_archive(root: Path, data: dict) -> None:
    path = root / "market-intelligence-archive.html"
    html = read(path)
    href = f'/dse-wrap-{data["date"]}'
    if href in html:
        return
    excerpt = html_escape((data.get("lead") or "")[:420])
    row = (
        '<div class="arc-row">\n'
        f'<div style="font-size: 0.72rem; font-weight: 700; color: var(--gold); text-transform: uppercase; letter-spacing: 0.5px;">{archive_date(data["date"])}</div>\n'
        f'<div><div style="font-weight: 700; font-size: 0.88rem; color: var(--navy); margin-bottom: 0.2rem; line-height: 1.3;">Daily DSE Wrap | {html_escape(data["display_date"])}</div>'
        f'<div style="font-size: 0.78rem; color: rgba(11,29,58,0.5); line-height: 1.4;">{excerpt}</div></div>\n'
        f'<a href="{href}" style="font-size: 0.78rem; font-weight: 700; color: var(--gold); text-decoration: none; white-space: nowrap;">Read &rarr;</a>\n'
        "</div>\n"
    )
    html = replace_once(
        html,
        r'(<div id="archiveList"[^>]*>\s*)',
        rf"\1\n{row}",
        "archive list insert",
    )
    write(path, html)


def update_heatmap(root: Path, stocks: list[dict]) -> None:
    path = root / "script.min.js"
    if not path.exists():
        return
    html = read(path)
    match = re.search(r"const data = \[(\{symbol:'[^']+'.*?\})\];", html)
    if not match:
        return
    existing = re.findall(
        r"\{symbol:'([^']+)',marketCap:([0-9.]+),change:([+\-0-9.]+)\}",
        match.group(1),
    )
    by_ticker = {s["ticker"]: s for s in stocks}
    parts = []
    for symbol, cap, _old in existing:
        change = by_ticker.get(symbol, {}).get("change_pct")
        if change is None:
            change = float(_old)
        parts.append(f"{{symbol:'{symbol}',marketCap:{cap},change:{change}}}")
    html = html[: match.start()] + "const data = [" + ",".join(parts) + "];" + html[match.end() :]
    write(path, html)
