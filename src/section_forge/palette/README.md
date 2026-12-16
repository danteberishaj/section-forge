# palette: colour research

Turns a brief's tone into colour roles. Used by the `color-palette` skill.

| File | What |
|---|---|
| `color.py` | hex ↔ OKLCH, WCAG contrast, palette features (lightness, chroma, warmth, hue spread), harmony type |
| `tone.py` | `tone_profile(brief, direction)`: surface, accent chroma band, warmth, number of accents, allowed harmonies, brand anchors |
| `extract.py` | palette from an image: swatch-chip strip (palette cards, pins), flat swatches, else OKLab k-means |
| `sources.py` | Design Seeds feed (robots-checked, rate-limited, cached in `$SF_DATA/palettes/index.json`), library templates, user images |
| `score.py` | 0–100 tone fit with reasons; `build_roles` (brand anchors first) and `check_roles` (every pair against WCAG) |
| `pipeline.py` | `run()`: tone → candidates → scores → top 4 previews → `palette.json` / `palette.md`; recent-use memory |
| `cli.py` | `sf palette run / validate / tokens / record` |

Sources that disallow automated access in robots.txt (Pinterest, Dribbble, Behance, Coolors, Color Hunt, Reddit, Figma
Community) are never fetched. The user saves pins they like and passes them with `--image`.

`palette.json` validates against `schemas/palette.schema.json`. Roles: `bg surface border text text-muted accent
accent-strong accent-button on-accent accent-text accent-2 focus success warning danger inverse-bg inverse-text`.
