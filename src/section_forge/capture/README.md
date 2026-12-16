# section_forge.capture

Playwright (Python, Chromium) commands used by both skills: `uv run sf capture …`.

| Command | Does | Output |
|---|---|---|
| `crawl --list trending,best [--category agency] --max-templates 5 [--skip slugs]` | Framer marketplace list → template pages → "Show Preview" site → segment + shallow capture | `data/crawls/<run>/index.json`, `<slug>/sections.json`, `<slug>/section-NN-<archetype>.png` |
| `segment <url>` | Split one page into sections (selector, archetype guess, outline, box) + a screenshot each | `data/segments/<id>/` |
| `section <url> -s <css>` | Deep capture at 1440/1024/768/390: element tree, styles, tokens, contrast, hover/active/focus deltas with measured timing, keyboard order, axe, aria snapshot, entrance/scroll/WAAPI motion, 320/1920 overflow, painted `::before/::after`, a wireframe per breakpoint; each breakpoint is captured frozen (clock + animations paused) | `data/captures/<id>/capture.json`, `screenshots/<bp>.png`, `screenshots/wire-<bp>.png` |
| `verify <capture_dir> <rebuild_url> -s <css>` | Capture a rebuild the same way and compare: edge-map layout diff, SSIM, element boxes (matched by text), animation timings | `<capture_dir>/verify/verify-report.json`, `diff-<bp>.png` |
| `diff <a.png> <b.png>` | Pixel %, layout-edge %, worst-tile edge %, SSIM for two screenshots | exit 1 outside thresholds |

Specs built from captures (grey-box + wireframe diff) live in `section_forge.spec`: `uv run sf spec …`.

## Modules

| File | Role |
|---|---|
| `section.py` | Deep capture orchestration (`capture_section`) |
| `js/helpers.js` | In-page helpers (`window.__sf`): element ids, style sampling, animations, focus walk, hover sampling |
| `js/extract.js` | Meaningful element tree + styles + contrast for one breakpoint; boxes at 0.01 px; positioned pseudo-elements that paint become `::before`/`::after` nodes (pre-transform box + transform); effective background only from ancestors that cover the element |
| `js/wireframe.js` | Wireframe view of a section (text → ink blocks, media → grey / outlines, solid fills and borders redrawn from measured boxes, clipped to ancestors' overflow, masks and text gradients stripped, outside hidden); used at capture time and on grey-boxes |
| `js/segment.js` | Page → sections. Sees through `display: contents` wrappers, skips empty decor layers and floating badges, expands the dominant container (`<main>`) |
| `segment.py` | Archetype guess (layer name → heading → structure), shallow capture |
| `crawl.py` | Framer marketplace adapter, per-host rate limit, robots per URL |
| `analysis.py` | Entrance/scroll/hover timing from samples, style deltas, token summary |
| `diff.py` | Pixel / Sobel edge-map / worst-tile / SSIM comparison (numpy only); `tolerance_px` sets how far an edge may move |
| `verify.py` | Rebuild vs source report |
| `robots.py` | robots.txt check (`SectionForgeBot` token in the user agent) |

## Framer specifics (checked Dec 2026)

- Lists: Trending `/marketplace/templates/`, Best `/marketplace/templates/explore/best/`, Recent `/explore/recent/`; categories `/marketplace/templates/categories/<slug>/`. robots.txt disallows `?sort=` URLs, so we never use them.
- Preview sites (`*.framer.website`) allow all crawling. Sections are usually `<section data-framer-name="…">` inside `display: contents` wrappers; navs are often fixed and hide on scroll; the "Made in Framer" badge is hidden before screenshots.
- Framer swaps DOM variants when the viewport changes, so element ids are re-assigned after every resize; ids are comparable across breakpoints only where the structure is the same.
- Hovers are mostly JS (Framer Motion), so the CSS `transition` reads `0s`: use `states.hover_timing`, which is measured.

## Politeness and rights

robots.txt per URL, ≥ 3 s between requests to one host, capped templates per run, cache-first via the library (M2). Screenshots and measurements are kept for reference only. Never copy source copy, images, logos, icons, video or font files into a build.

## Not yet

Font metrics (x-height, cap height), `:disabled` / expanded states, a per-breakpoint motion pass, and automatic state replay in `verify`.
