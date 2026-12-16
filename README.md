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
| **Site Builder** agent | [`.claude/agents/site-builder.md`](.claude/agents/site-builder.md) | Always runs ① then ②, then unifies the chosen sections into one design system and builds the app. |
| **Section Library** | [`packages/library`](packages/library/README.md) | Vector + relational store of captured sections, exposed as an MCP server. Tracks usage and past-site fingerprints so new builds stay different. |
| **Capture engine** | [`packages/capture`](packages/capture/README.md) | Playwright-based crawler/extractor used by both skills. |

## Docs

- [docs/PLAN.md](docs/PLAN.md) — goals, architecture, pipeline, milestones
- [docs/RAG.md](docs/RAG.md) — library schema, retrieval scoring, anti-repetition rules
- [docs/SECTION-SPEC.md](docs/SECTION-SPEC.md) — what "reverse-engineered down to the dot" means, field by field
- [schemas/](schemas/) — JSON Schemas for the content brief, section spec and section plan
