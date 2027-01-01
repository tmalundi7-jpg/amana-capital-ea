from __future__ import annotations

import re
from pathlib import Path


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")


def replace_once(html: str, pattern: str, repl: str, label: str, flags: int = re.S) -> str:
    new, n = re.subn(pattern, repl, html, count=1, flags=flags)
    if n != 1:
        raise RuntimeError(f"Could not update {label}: pattern matched {n} times")
    return new


def latest_wrap(root: Path) -> Path | None:
    wraps = sorted(root.glob("dse-wrap-????-??-??.html"))
    return wraps[-1] if wraps else None
