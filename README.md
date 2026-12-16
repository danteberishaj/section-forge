# Section Forge

An agent (Python) that builds Next.js websites by **researching proven website sections**, **reverse-engineering them precisely**, and **recombining them around your content** — with a section library (RAG) that keeps every build fresh instead of repeating the same layouts.

> Status: **planning** (milestone M0). See [docs/PLAN.md](docs/PLAN.md).

## How it works

```
 Content brief ──▶ ① Design Research ──▶ ② Section Reverse-Engineering ──▶ ③ Build ──▶ ④ Record
 (your product,     (picks sections from    (layout, tokens, a11y,           (design system,  (usage + site
  copy, brand)       the library / Framer    interactions, down to            components,      fingerprint
                     marketplace, maps your  the pixel, verified by           pages, QA)       back into RAG)
                     content onto them)      visual diff)
                              ▲                                                                   │
                              └──────────────────── Section Library (RAG) ◀───────────────────────┘
```

| Part | Where | What it does |
|---|---|---|
| **Design Research** skill | [`.claude/skills/design-research`](.claude/skills/design-research/SKILL.md) | Pulls candidate sections from the library (crawling Framer marketplace trending / best templates only to fill gaps), picks a mix from several source sites, and writes a *section plan* showing how your content fits each one. |
| **Section Reverse-Engineer** skill | [`.claude/skills/section-reverse-engineer`](.claude/skills/section-reverse-engineer/SKILL.md) | Captures each chosen section at 4 breakpoints: DOM structure, computed styles, tokens, accessibility tree, hover/focus/scroll interactions and animation timings. Outputs a machine-readable **section spec**, checked by rebuild + pixel diff. |
| **Image Audit** skill | [`.claude/skills/image-audit`](.claude/skills/image-audit/SKILL.md) | Checks the user's images against what each section needs (resolution, crop, sharpness, consistency, palette, rights), prepares the final exports, and audits the built site's images (alt, sizing, srcset, lazy/LCP, layout shift, text over images). Working checker: [`src/section_forge/image_audit`](src/section_forge/image_audit/README.md). |
| **Design principles** | [`docs/design-principles.md`](docs/design-principles.md) | The standard every skill judges against: hierarchy, typography, space, colour, composition, imagery, motion, accessibility, copy, conversion, responsive, performance, distinctiveness. |
| **Site Builder** agent | [`.claude/agents/site-builder.md`](.claude/agents/site-builder.md) | Always runs ① then ②, checks images, then unifies the chosen sections into one design system, builds, reviews against the principles and passes a QA gate. |
| **Section Library** | [`src/section_forge/library`](src/section_forge/library/README.md) | Vector + relational store of captured sections, exposed as an MCP server. Tracks usage and past-site fingerprints so new builds stay different. |
| **Colour palette** | [`src/section_forge/palette`](src/section_forge/palette/README.md) | `sf palette`: brief tone → palettes from Design Seeds, the library and the user's saved pins → scored against the tone → colour roles that pass WCAG → `palette.json` + previews. |
| **Section specs** | [`src/section_forge/spec`](src/section_forge/spec/README.md) | `sf spec`: library section → deep capture → schema-valid `spec.json` (layout per breakpoint, tokens, states and motion with reduced variants, a11y issues with fixes, content slots, image needs; no source copy) → grey-box rebuild compared with the source's wireframe → `verified` in the library. |
| **Builder** | [`src/section_forge/build`](src/section_forge/build/README.md) | `sf build`: approved plan → Next.js scaffold → design system synthesised from the palette and specs → per-section build briefs → components → design review → **QA gate** (axe, keyboard, overflow, reduced motion, no-JS, no source copy, image audit, Lighthouse) → usage recorded. |
| **Research pipeline** | [`src/section_forge/research`](src/section_forge/research/README.md) | `sf research`: brief → slots with content shapes → library search → crawls only for gaps → draft section plan with fit notes, novelty check and an approval document. |
| **Capture engine** | [`src/section_forge/capture`](src/section_forge/capture/README.md) | Playwright (Python) crawler/extractor used by both skills. |

## Docs

- [docs/PLAN.md](docs/PLAN.md) — goals, architecture, pipeline, milestones
- [docs/design-principles.md](docs/design-principles.md) — the design standard
- [docs/RAG.md](docs/RAG.md) — library schema, retrieval scoring, anti-repetition rules
- [docs/SECTION-SPEC.md](docs/SECTION-SPEC.md) — what "reverse-engineered down to the dot" means, field by field
- [schemas/](schemas/) — JSON Schemas for the content brief, section spec and section plan

## Setup

Needs [uv](https://docs.astral.sh/uv/) (installs Python 3.13 for you) and Node 20+ (only to build the generated Next.js sites).

```
uv sync --group dev
uv run playwright install chromium
uv run pytest
uv run sf --help
```
