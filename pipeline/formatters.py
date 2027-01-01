"""Number and date formatting that matches the published site."""
from __future__ import annotations

from datetime import date, datetime, timedelta


MINUS = "−"


def parse_iso(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def fmt_index(value: float) -> str:
    return f"{value:,.2f}"


def fmt_plain(value: float, decimals: int = 2) -> str:
    return f"{value:,.{decimals}f}"


def fmt_int(value: int | float) -> str:
    return f"{int(value):,}"


def fmt_signed(value: float, decimals: int = 2, suffix: str = "") -> str:
    sign = "+" if value > 0 else (MINUS if value < 0 else "")
    return f"{sign}{abs(value):,.{decimals}f}{suffix}"


def fmt_pct(value: float, decimals: int = 2) -> str:
    return fmt_signed(value, decimals, "%")


def fmt_pts(value: float) -> str:
    return fmt_signed(value, 2)


def direction_class(value: float, up: str = "up", down: str = "down", flat: str = "flat") -> str:
    if value > 0:
        return up
    if value < 0:
        return down
    return flat


def compact_turnover(amount: float) -> str:
    if amount >= 1_000_000_000:
        return f"{amount / 1_000_000_000:.2f}bn"
    if amount >= 1_000_000:
        return f"{amount / 1_000_000:.2f}m"
    if amount >= 1_000:
        return f"{amount / 1_000:.1f}k"
    return f"{int(amount):,}"


def weekday_name(iso: str) -> str:
    return parse_iso(iso).strftime("%A")


def long_as_of(iso: str) -> str:
    d = parse_iso(iso)
    return f"{d.strftime('%A')}, {d.day} {d.strftime('%B %Y')}"


def prices_as_of(iso: str) -> str:
    d = parse_iso(iso)
    suffix = "th"
    if d.day % 10 == 1 and d.day != 11:
        suffix = "st"
    elif d.day % 10 == 2 and d.day != 12:
        suffix = "nd"
    elif d.day % 10 == 3 and d.day != 13:
        suffix = "rd"
    return f"End-of-Day, {d.strftime('%A')} {d.day}{suffix} {d.strftime('%B %Y')}"


def archive_date(iso: str) -> str:
    d = parse_iso(iso)
    return f"{d.day} {d.strftime('%b %Y')}"


def mi_session_label(iso: str) -> str:
    d = parse_iso(iso)
    return f"{d.day} {d.strftime('%B %Y')}"


def next_weekday(iso: str) -> date:
    d = parse_iso(iso) + timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def html_escape(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
