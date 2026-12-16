# section_forge.capture

Playwright (Python) commands used by both skills: `uv run sf capture …`.

| Command | Does |
|---|---|
| `capture crawl --source framer-marketplace --list featured,top-rated --category <c> --max-templates N` | Lists templates, opens previews, segments pages into sections, shallow-captures (screenshot, outline, archetype) |
| `capture section <url> --selector <css> --breakpoints 1440,1024,768,390 --states --scroll --a11y --animations` | Deep capture for a spec |
| `capture verify <spec.json>` | Grey-box rebuild, screenshots, pixelmatch + SSIM diff |

Politeness: robots.txt, per-host rate limit, generic user agent, cache-first via the library. Never stores source media or font files.

Status: not started (milestone M1).
