#!/usr/bin/env python3
"""Convert public HTML pages into Astro content files.

Reads the current static site and writes one JSON document per public page.
Junk, test, and restricted files are listed in the coverage report and are
not treated as public pages.
"""
from __future__ import annotations

import json
import re
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "astro-demo" / "src" / "data" / "pages"
REPORT = ROOT / "docs" / "demo" / "page-coverage.json"

SKIP_EXACT = {
    "dashboard.html": "Mock client portal with fake holdings; not migrated as a live page.",
    "monitoring.html": "Restricted by .htaccess to a local IP range; not a public page.",
    "live_site.html": "Scratch copy of an older homepage, not a public route.",
    "old_archive.html": "Superseded archive draft.",
    "old_education.html": "Superseded education draft.",
    "preview_02sep.html": "Preview artifact.",
    "cp_old.html": "Old current-prices draft.",
    "wrap_template.html": "Template, not a published page.",
    "footer.html": "Footer fragment.",
    "carousel.html": "Unused experiment.",
    "linkedin-banner.html": "Social asset, not a site page.",
    "linkedin-profile-pic.html": "Social asset, not a site page.",
    "stationery.html": "Internal asset page.",
    "scratch1.html": "Scratch file.",
    "scratch2.html": "Scratch file.",
    "test_index.html": "Test copy.",
    "test_mi.html": "Test copy.",
    "temp_new_14_wrap.html": "Temporary wrap draft.",
    "dse-wrap-2026-09-18_test.html": "Test wrap, not a published session.",
    "mammoth_output_10.html": "Parser dump, not a public page.",
    "mammoth_output_11.html": "Parser dump, not a public page.",
    "mammoth_output_12.html": "Parser dump, not a public page.",
    "mammoth_output_prices_12.html": "Parser dump, not a public page.",
}

# Custom Astro pages already rebuilt with the new look. Still given content
# equivalents where the source HTML exists, except the homepage which stays custom.
CUSTOM = {"index.html", "current-prices.html", "market-intelligence.html"}


def public_sources() -> list[Path]:
    files = []
    for path in sorted(ROOT.glob("*.html")):
        name = path.name
        if name in SKIP_EXACT:
            continue
        if name.startswith("dse-wrap-") and name.endswith(".html"):
            files.append(path)
            continue
        if name.startswith("article-") or name in {
            "about.html",
            "contact.html",
            "investor-education.html",
            "investing-101-1.html",
            "investing-101-2.html",
            "bond-calculator.html",
            "compound-wealth.html",
            "risk-profiler.html",
            "market-intelligence-archive.html",
            "privacy-policy.html",
            "privacy.html",
            "terms-of-service.html",
            "terms.html",
            "cookie-policy.html",
            "cookies.html",
            "complaints-procedure.html",
            "current-prices.html",
            "market-intelligence.html",
            "index.html",
        }:
            files.append(path)
    return files


def slug_for(name: str) -> str:
    return name[:-5] if name.endswith(".html") else name


def extract_title(html: str, fallback: str) -> str:
    match = re.search(r"<title>(.*?)</title>", html, re.S | re.I)
    if not match:
        return fallback
    return unescape(re.sub(r"\s+", " ", match.group(1))).strip()


def extract_main(html: str) -> str:
    match = re.search(r"<main\b[^>]*>(.*)</main>", html, re.S | re.I)
    if match:
        return match.group(1)
    body = re.search(r"<body\b[^>]*>(.*)</body>", html, re.S | re.I)
    chunk = body.group(1) if body else html
    chunk = re.sub(r"<nav\b[^>]*>.*?</nav>", "", chunk, flags=re.S | re.I)
    chunk = re.sub(r"<footer\b[^>]*>.*?</footer>", "", chunk, flags=re.S | re.I)
    return chunk


def extract_styles(html: str) -> str:
    styles = re.findall(r"<style\b[^>]*>(.*?)</style>", html, re.S | re.I)
    return "\n".join(styles)


def extract_scripts(html: str) -> list[dict]:
    scripts = []
    for match in re.finditer(r"<script\b([^>]*)>(.*?)</script>", html, re.S | re.I):
        attrs, body = match.group(1), match.group(2)
        src_match = re.search(r'\bsrc=["\']([^"\']+)["\']', attrs, re.I)
        src = src_match.group(1) if src_match else ""
        blob = (src + " " + body).lower()
        if any(skip in blob for skip in ("weglot", "cloudflare", "cdn-cgi", "consent.js", "challenge-platform")):
            continue
        if src:
            scripts.append({"src": src, "body": ""})
        elif body.strip():
            scripts.append({"src": "", "body": body})
    return scripts


def rewrite_links(html: str) -> str:
    def repl(match: re.Match) -> str:
        attr, quote, url = match.group(1), match.group(2), match.group(3)
        if url.startswith(("http://", "https://", "mailto:", "tel:", "#", "javascript:")):
            return match.group(0)
        clean = url.split("#")[0].split("?")[0]
        frag = ""
        if "#" in url:
            frag = "#" + url.split("#", 1)[1]
        if clean in {"", "/", "/index", "/index.html", "index.html"}:
            return f"{attr}={quote}/{frag}{quote}"
        clean = clean.lstrip("./")
        if clean.startswith("/"):
            clean = clean[1:]
        if clean.endswith(".html"):
            clean = clean[:-5]
        return f"{attr}={quote}/{clean}{frag}{quote}"

    return re.sub(r'\b(href|src)=([\'"])([^\'"]+)\2', repl, html)


def convert(path: Path) -> dict:
    html = path.read_text(encoding="utf-8", errors="replace")
    main = rewrite_links(extract_main(html))
    scripts = extract_scripts(html)
    for script in scripts:
        if script["src"]:
            script["src"] = rewrite_links(f'src="{script["src"]}"').split("=", 1)[1].strip('"')
    return {
        "source": path.name,
        "slug": slug_for(path.name),
        "title": extract_title(html, path.stem),
        "html": main,
        "css": extract_styles(html),
        "scripts": scripts,
        "custom_shell": path.name in CUSTOM,
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.json"):
        old.unlink()

    migrated = []
    for path in public_sources():
        if path.name == "index.html":
            migrated.append({
                "source": "index.html",
                "slug": "",
                "route": "/",
                "status": "migrated",
                "note": "Rebuilt as the Astro homepage with the new look.",
            })
            continue
        doc = convert(path)
        (OUT / f"{doc['slug']}.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        migrated.append({
            "source": path.name,
            "slug": doc["slug"],
            "route": f"/{doc['slug']}",
            "status": "migrated",
            "note": "Converted from HTML into the Astro content layer.",
        })

    skipped = [
        {"source": name, "status": "not_migrated", "note": reason}
        for name, reason in sorted(SKIP_EXACT.items())
    ]
    report = {
        "migrated_count": len(migrated),
        "skipped_count": len(skipped),
        "migrated": migrated,
        "skipped": skipped,
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Migrated {len(migrated)} public pages; skipped {len(skipped)} non-public files")


if __name__ == "__main__":
    main()
