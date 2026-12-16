# Section Forge

An agent that builds frontend web apps by **researching proven website sections**, **reverse-engineering them precisely**, and **recombining them around your content** — with a section library (RAG) that keeps every build fresh instead of repeating the same layouts.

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
| **Design Research** skill | [`.claude/skills/design-research`](.claude/skills/design-research/SKILL.md) | Pulls candidate sections from the library (crawling Framer marketplace featured / top-rated templates only to fill gaps), picks a mix from several source sites, and writes a *section plan* showing how your content fits each one. |
| **Section Reverse-Engineer** skill | [`.claude/skills/section-reverse-engineer`](.claude/skills/section-reverse-engineer/SKILL.md) | Captures each chosen section at 4 breakpoints: DOM structure, computed styles, tokens, accessibility tree, hover/focus/scroll interactions and animation timings. Outputs a machine-readable **section spec**, checked by rebuild + pixel diff. |
| **Image Audit** skill | [`.claude/skills/image-audit`](.claude/skills/image-audit/SKILL.md) | Checks the user's images against what each section needs (resolution, crop, sharpness, consistency, palette, rights), prepares the final exports, and audits the built site's images (alt, sizing, srcset, lazy/LCP, layout shift, text over images). Working checker in [`packages/image-audit`](packages/image-audit/README.md). |
| **Design principles** | [`docs/design-principles.md`](docs/design-principles.md) | The standard every skill judges against: hierarchy, typography, space, colour, composition, imagery, motion, accessibility, copy, conversion, responsive, performance, distinctiveness. |
| **Site Builder** agent | [`.claude/agents/site-builder.md`](.claude/agents/site-builder.md) | Always runs ① then ②, checks images, then unifies the chosen sections into one design system, builds, reviews against the principles and passes a QA gate. |
| **Section Library** | [`packages/library`](packages/library/README.md) | Vector + relational store of captured sections, exposed as an MCP server. Tracks usage and past-site fingerprints so new builds stay different. |
| **Capture engine** | [`packages/capture`](packages/capture/README.md) | Playwright-based crawler/extractor used by both skills. |

## Docs

- [docs/PLAN.md](docs/PLAN.md) — goals, architecture, pipeline, milestones
- [docs/design-principles.md](docs/design-principles.md) — the design standard
- [docs/RAG.md](docs/RAG.md) — library schema, retrieval scoring, anti-repetition rules
- [docs/SECTION-SPEC.md](docs/SECTION-SPEC.md) — what "reverse-engineered down to the dot" means, field by field
- [schemas/](schemas/) — JSON Schemas for the content brief, section spec and section plan
