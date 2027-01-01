# Amana Capital EA — analysis and upgrade demo

**Status:** local demo only. Nothing in this branch has been merged, deployed, or published.

Repository: [tmalundi7-jpg/amana-capital-ea](https://github.com/tmalundi7-jpg/amana-capital-ea)  
Live site checked: [https://www.amana-capital-ea.co.tz/](https://www.amana-capital-ea.co.tz/)  
Demo branch: `cursor/daily-pipeline-upgrade-9d7a`

## What this repository is

This is **not** a trading Expert Advisor. It is the public website of **Amana Capital East Africa**, a Dar es Salaam research publisher covering the Dar es Salaam Stock Exchange (DSE).

Verified from the tree, GitHub metadata, and the live site:

- Static HTML/CSS/JS site. Homepage `index.html`, about 232 HTML files, 122 dated `dse-wrap-*.html` pages, `CNAME` pointing at `www.amana-capital-ea.co.tz`.
- `.htaccess` only restricts `monitoring.html` to a local IP range. There is no application server in the production path.
- GitHub Pages deploys `main`. Recent “pages build and deployment” runs succeed.
- Daily updates are done by hand-written Python that patches HTML. The repo contains **526 Python files**, including **143 `fix_*.py`**, **89 `update_*.py`**, and **17 `apply_*.py`** scripts.
- A documented automation path exists (`README_AUTOMATION.md`, `generate_daily_update.py`, `data/daily_data.json`) but it does not match the current pages and does not publish wraps.
- A half-built client portal (`dashboard.html`, `templates/auth`, `templates/portfolio`, Flask stubs) is publicly reachable and listed in `sitemap.xml`.

The business content is market intelligence: daily wraps, current prices, education articles, bond calculator, and contact. There is no order routing, brokerage, or live trading engine.

## How it is built and run

1. An analyst or agent extracts a daily wrap, often from a Word document.
2. One-off scripts rewrite `index.html`, `current-prices.html`, `market-intelligence.html`, the archive, and a new wrap file.
3. A commit is pushed to `main`.
4. GitHub Pages publishes the static files. Cloudflare sits in front of the live domain.

Local preview of the current site:

```bash
python3 -m http.server 8000
```

There is no package lock for the website, no shared template for the live pages, and no automated test suite on `main`.

## Findings, ranked by severity

### 1. Critical — public pages disagree, and the live site is stale

As of 29 December 2026 the live homepage and wrap still show **Monday, 21 December 2026**. The freshness monitor failed on 28 December because `dse-wrap-2026-12-28.html` is missing.

On the same published session:

| Surface | DSEI | Notes |
|---|---|---|
| Homepage / Market Intelligence / wrap | 4,451.62 | Matches the 21 Dec wrap |
| Current Prices board | **4,572.74** | October-era index print, while the date line says 21 Dec |
| Current Prices block chip | CRDB 400,000 shares | Wrap says no block trade that session |
| Archive | latest row is **18 Dec** | 21 Dec wrap exists but was not archived |
| Market Intelligence | stray `>>>` after the session board | Visible markup leak |

The 21 Dec wrap movers table also omits CRDB, the session’s largest traded counter (357,007 shares).

### 2. Critical — the advertised automation cannot publish, and the old generator can corrupt prices

`data/daily_data.json` is still a **3 July 2026** payload. `generate_daily_update.py` looks for homepage markers that `index.html` no longer has, and wrap generation is a `pass`.

A local replay of the legacy generator:

- exited with `jinja2.exceptions.UndefinedError: 'dict object' has no attribute 'analysis'`
- left the homepage unchanged
- **rewrote the current-prices table with July closes** (CRDB 2,800) because `<!-- PRICES_TABLE_START -->` still exists

`.github/workflows/daily_wrap.yml` on `main` is also unsafe if it ever succeeded: it would `git add .` and `git push origin main`. Its cron expression `'14:00 * * 1-5'` is invalid. Recent Daily Wrap Automation runs have no jobs and conclude failure.

### 3. High — unfinished portal and placeholder secrets are public

`https://www.amana-capital-ea.co.tz/dashboard.html` serves a mock client portal (“John Doe”, fake holdings, DSEI 2,341.52). Nested templates are fragments, not a working app. `.env.example` contains placeholder values such as `JWT_SECRET=super_secret_key`. These are not live credentials, but the portal should not be public.

The Weglot key in page HTML is a client-side translation key. It is expected to be public, but it is copied onto almost every page.

### 4. High — maintenance model does not scale

961 tracked files, 775 commits, hundreds of throwaway scripts, leftover `test_*.html`, `old_*.html`, `temp_revert/`, and `live_site.html`. Daily publishing depends on regex patches. That is why the prices board, archive, and wrap drifted apart.

### 5. Medium — design tokens are split across files

Canonical tokens in `style.css`:

- Navy `#0A1628` / `#0F223D`
- Cream `#FBF7F0`, stone `#EAE3D5`
- Gold `#c9a227`, gold ink `#8a6d1c`
- Gain `#16A34A`, loss `#DC2626`

The homepage also uses `#0a1830`, `#E0D8C4`, `#C8962E`, and `#faf6ee`. The demo reuses this existing palette. It does not introduce a new brand colour.

### 6. Medium — no tests, stale QA scripts

`qa_verify_final.py` still checks 18 August 2026 strings. There is no CI that compares homepage, prices, and archive figures.

## Upgrade requested by the owner

The owner asked for two things in the demo:

1. A **new look**, keeping the current colour theme.
2. A **move to a newer platform**, so daily updates go through content files and templates instead of regex-patching HTML.

The earlier README said the visual design was locked unless the owner asked. This request is that ask.

### Platform choice: Astro, static output

Astro is the best fit for this site.

- The product is a content site: wraps, prices, education, marketing pages. It does not need a React application runtime.
- Astro builds to static HTML, which matches the current GitHub Pages / Cloudflare hosting.
- Pages are templates. Session data lives in JSON. A daily update edits `src/data/session.json` (later, one file per wrap) and rebuilds.
- Next.js static export would also work, but it adds a React toolchain the current site does not need.
- Staying on hand-edited HTML would keep the failure mode that produced the 4,572.74 / 4,451.62 split.

### What the demo includes

Folder: `astro-demo/`

- New layout, same navy / cream / gold / gain / loss colours, same Cormorant Garamond + Inter pairing.
- The homepage, current prices, and market intelligence are rebuilt templates fed by `src/data/session.json`.
- Every other public page was converted by `scripts/migrate_public_pages.py` into `astro-demo/src/data/pages/*.json` and rendered through the new shell.
- Coverage: 182 public pages migrated. 23 non-public files were skipped and listed in `docs/demo/PAGE_COVERAGE.md`.
- Internal link check: 182/182 routes present. One broken link remains, `/education/building-your-portfolio`, and that URL is already missing on the current site.
- A gold banner marks the build as a local demo.

This branch also keeps a Python consistency pipeline (`pipeline/`, `generate_daily_update.py`) that can repair the current HTML. The owner’s platform request is the Astro demo.

## How to run the demo

Current site, for comparison:

```bash
python3 -m http.server 8770
```

Astro demo:

```bash
cd astro-demo
npm install
npm run dev
```

Open:

- Current: http://127.0.0.1:8770/index.html
- Demo: http://127.0.0.1:4321/
- Demo wrap: http://127.0.0.1:4321/dse-wrap-2026-12-21
- Demo prices: http://127.0.0.1:4321/current-prices
- Coverage list: `docs/demo/PAGE_COVERAGE.md`

Static build check, still local:

```bash
cd astro-demo
npm run build
```

Do not deploy `dist/`. Do not merge this branch until the owner reviews it.

## Evidence

Local demo servers were run. Screenshots are in `docs/demo/screenshots/` and in the PR artifacts:

- `current-home-desktop.png` / `demo-home-desktop.png`
- `side-by-side-home-desktop.png`
- `current-home-mobile.png` / `demo-home-mobile.png`
- `side-by-side-home-mobile.png`
- `demo-wrap-desktop.png` / `demo-wrap-mobile.png`
- `demo-prices-desktop.png`
- `side-by-side-wrap-desktop.png`

The prices demo shows DSEI **4,451.62** and CRDB **2,740**, from the same session file as the homepage.

`docs/demo/before_after_report.txt` records the older HTML-pipeline replay: current pages inconsistent, legacy generator failed and dirtied the prices table, repaired HTML consistent.

## Migration plan

Nothing below should be done on the live `main` branch until the owner approves.

1. **Freeze the content contract.** One JSON schema for a session: date, indices, turnover, stocks, headline, lead, wrap sections. The 21 Dec fixture is the first example.
2. **Stand up Astro beside the current site.** Keep `astro-demo/` as the new app. Do not delete the HTML site yet.
3. **Port the remaining public routes.** About, contact, education hub and articles, bond calculator, compound wealth, risk profiler, legal pages. Education articles can become a content collection.
4. **Move daily publishing to content files.** A script writes `src/content/wraps/YYYY-MM-DD.json` and updates the latest-session pointer. Astro rebuilds homepage, prices, archive, and the wrap from those files.
5. **Preserve URLs.** Keep `/dse-wrap-YYYY-MM-DD` or add redirects from the old `.html` paths. Keep the current `CNAME`.
6. **Take the mock portal offline.** Remove `dashboard.html` from the sitemap and from public hosting until a real authenticated app exists.
7. **Replace the unsafe workflow.** CI should build Astro and run consistency checks. It should not push generated HTML to `main`.
8. **Cut over only after a side-by-side review.** Preview the Astro build, compare figures with the last published wrap, then switch hosting. Until that review, `main` stays the live site.
9. **Retire the patch scripts.** After cutover, archive `fix_*.py` / `update_*.py` rather than using them on generated pages.

## Risks and follow-ups

- This branch must not be merged or deployed without an explicit owner decision. GitHub Pages publishes `main`.
- The Astro demo now covers the public pages, but migrated inner content still uses the original page CSS inside the new shell. A later pass can restyle those interiors more tightly.
- `dashboard.html` was not migrated as a public page because it is a mock portal with fake client data. `monitoring.html` was not migrated because `.htaccess` restricts it.
- Wrap editorial text in the demo is shortened from the published wrap. A full migration should keep the long-form wrap body.
- `astro-demo/package-lock.json` should be committed with the demo. `npm audit` reported dependency advisories in the Astro toolchain; review those before any production install.
- Public mock portal, stale prices board, and missing wraps after 21 December remain live until `main` is changed.
- Holiday gaps (Christmas week) may explain some missing wraps, but 28 December was a Monday and the monitor still failed.

## Constraint observed

No merge, no production deploy, no app publish, no live trading, no cache purge. Work is on `cursor/daily-pipeline-upgrade-9d7a` for draft review only.
