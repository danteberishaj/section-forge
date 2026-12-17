# Section Forge — Plan

## 1. Goal

Given a **content brief** (product, audience, copy, brand assets, pages needed), produce a production-quality frontend web app whose sections are:

1. **Sourced** from high-quality reference designs (Framer marketplace *Trending* and *Best* (top-rated) templates), chosen to fit *this* content.
2. **Understood precisely**: layout, spacing, type, color, motion, interaction states and accessibility, captured as a structured spec, not a vague "inspired by".
3. **Recombined and re-skinned**: sections from several sources merged into one coherent design system built from the user's brand.
4. **Never the same twice**: a library (RAG) remembers what has been captured and what has been used, so research is cheap and each new site differs from previous ones.

### Non-goals

- Cloning a template wholesale or shipping someone else's copy, images, logos or licensed fonts (see §8).
- A visual editor. Output is code (a repo the user owns).

## 2. The agent loop (always in this order)

```
0. INTAKE ─ content brief → schemas/content-brief.schema.json
1. DESIGN RESEARCH (skill)            ─ direction → slots → library first, crawl only for gaps
   → rubric scoring → image fit check (image-audit, fit mode) → page composition
   → section plan  (schemas/section-plan.schema.json)
2. SECTION REVERSE-ENGINEER (skill)   ─ deep spec for every planned section not yet fully specced
   → measurement, tokens, interactions, a11y audit + fixes, imagery needs, critique
   → section specs (schemas/section-spec.schema.json), verified by rebuild + pixel diff
3. IMAGES (image-audit, pre-build)    ─ crops, focal points, exports, alt text, rights
4. BUILD
   4a. Design-system synthesis: brand tokens + harmonised spacing/type/radius/motion scales
   4b. Component generation from specs, re-skinned with 4a tokens
   4c. Page composition + content fill (real copy from brief, never source copy)
   4d. Design review against docs/design-principles.md
   4e. QA: axe-core, keyboard walk-through, image-audit rendered mode, Lighthouse, responsive screenshots, reduced-motion check
5. RECORD ─ write usage + site fingerprint to the library
```

Every judgement in every step uses one standard: [design-principles.md](design-principles.md).

Steps 1 and 2 are mandatory for every build. The orchestrator ([`.claude/agents/site-builder.md`](../.claude/agents/site-builder.md)) refuses to start step 3 until a section plan exists and every planned section has a spec whose `verification.status` is `passed`.

## 3. Architecture

```
section-forge/
├─ .claude/
│  ├─ agents/site-builder.md            # orchestrator subagent
│  └─ skills/
│     ├─ design-research/          # SKILL.md + references/ (section rubric, page narratives)
│     ├─ color-palette/            # SKILL.md: tone-led palette research → colour roles
│     ├─ section-reverse-engineer/ # SKILL.md + references/ (measurement, interactions, a11y)
│     └─ image-audit/              # SKILL.md + references/ (image checklist)
├─ docs/design-principles.md       # the design standard all skills use
├─ pyproject.toml   # Python project (uv); `sf` command line
├─ src/section_forge/
│  ├─ cli.py        # `sf capture …`, `sf library …`, `sf research …`, `sf image-audit …`
│  ├─ capture/      # Playwright: crawl, segment, measure, record interactions, screenshot, verify
│  ├─ image_audit/  # file checks (Pillow/numpy) + rendered checks (rendered_audit.js in Chromium) — working
│  ├─ library/      # RAG store + MCP server (search_sections, get_spec, record_usage, …)
│  ├─ research/     # design-research pipeline: brief → slots → library + gap crawls → draft section plan
│  ├─ palette/      # color-palette: tone profile → researched palettes → WCAG-checked colour roles
│  ├─ spec/         # section specs: capture → spec → grey-box verify (M4)
│  ├─ build/        # sf build: scaffold, design-system synthesis, build briefs, review, QA gate, record (M5)
│  └─ agent/        # Claude Agent SDK runner for the site-builder (later; today the Claude Code site-builder agent drives `sf build`)
├─ tests/           # pytest; tests/fixtures/ holds local pages with planted cases
├─ schemas/         # JSON Schemas: brief, section spec, section plan, image manifest
├─ examples/briefs/ # sample content briefs (fictional products)
├─ templates/app/   # Next.js scaffold for generated sites
├─ data/            # local library (gitignored): sqlite db, vectors, screenshots
└─ projects/        # generated sites (gitignored, each its own repo)
```

### Two languages, on purpose

- **The agent and its tools are Python** (3.12+, managed with uv).
- **The websites it generates are Next.js** (TypeScript). Node is needed only to build and check those sites.
- JavaScript also appears inside the agent where it must: code evaluated in the browser page (`rendered_audit.js`, capture extractors).

### Runtime

- **Harness:** Claude Agent SDK for Python. It loads the skills (`.claude/skills/*/SKILL.md`), the site-builder agent and MCP servers, and gives the agent file and shell tools to write and build Next.js projects. Capture and image checks are `sf` commands the skills call.
- **Model:** `claude-opus-5-5` for planning, spec writing and building; cheaper subagents (e.g. `claude-haiku-5-5`) for bulk section tagging / captioning during crawls.
- **Later (M7):** move to hosted agents (Claude Managed Agents) with the capture engine in the session container and the library as a remote MCP server.

### Tech choices

**Agent (Python)**

| Concern | Choice | Why |
|---|---|---|
| Environment | uv, Python 3.13 | One tool for Python versions, deps and lockfile |
| Agent framework | Claude Agent SDK (Python) | Skills, subagents, MCP, file/shell tools built in |
| Capture | Playwright for Python (Chromium) | Computed styles, a11y snapshot, CDP pseudo-states, Web Animations API, screenshots at any DPR |
| A11y audit | axe-core injected via Playwright + keyboard walk | Automated + focus-order verification |
| Visual diff | Pillow + numpy (pixel %, Sobel edge-map %, SSIM) | Pixel-level and perceptual check of rebuilt sections |
| Image checks | Pillow + numpy (files), `rendered_audit.js` (pages) | See `src/section_forge/image_audit/README.md` |
| Library store | SQLite (metadata + float32 vectors), numpy brute-force search | One file, zero-ops; fast enough for tens of thousands of sections |
| Library API | MCP server, official `mcp` Python SDK | The agent queries it as tools |
| Section features | Local, deterministic: visual (colour/edge grid, tone, hue), structure and content-shape vectors + mood tags | Search by look, structure and content fit; explainable; no API key. Hosted multimodal embeddings optional later |
| CLI / validation / tests | Typer, Pydantic + jsonschema, pytest | |

**Generated websites (Next.js)**

| Concern | Choice | Why |
|---|---|---|
| Framework | Next.js (App Router) + TypeScript | Routing, metadata, image and font optimisation built in |
| Styling | Tailwind CSS with design tokens as CSS variables | Tokens from design-system synthesis map 1:1 |
| Motion | Motion (+ CSS where enough) | Springs/stagger with reduced-motion support |
| Images | `<picture>` (AVIF + WebP) from `sf image-audit export`'s `images.json` | srcset per format, lazy loading, LCP `fetchpriority`, explicit sizes → matches image-audit rules (`next/image` can't optimise in a static export) |
| Fonts | `next/font` (self-hosted) | No layout shift; licensed or open fonts only |
| QA | Playwright (from Python) + axe + Lighthouse CLI | Same tools as capture |

## 4. Skill 1: Design Research

**Input:** content brief. **Output:** section plan.

1. **Derive slots** from the brief: for each page, an ordered list of needed slots (`hero`, `logo-cloud`, `feature-grid`, `bento`, `how-it-works`, `testimonials`, `pricing`, `faq`, `cta`, `footer`, …) with content shape (e.g. "3 features, short titles, one product screenshot").
2. **Query the library** per slot (`search_sections`) with the content shape + brand mood. Retrieval applies the diversity rules in [RAG.md](RAG.md).
3. **Coverage check:** if a slot has fewer than *N* (default 6) eligible candidates after diversity filtering, or the best candidates are stale (>90 days), run a **targeted crawl**: Framer marketplace Trending / Best listing → template preview sites → segment into sections → shallow capture (screenshot + outline + archetype tag) → library.
4. **Select**: choose one candidate per slot so that the page uses **≥3 different source sites**, no source site gives more than 40% of sections, and the site fingerprint passes the novelty check against past builds.
5. **Fit notes**: for every chosen section, describe how the user's content maps onto it: slot-by-slot copy lengths, media replacements, what to add/remove (e.g. "source has 6 cards, brief has 4 → switch to 2×2 bento, keep stagger animation").
6. Write `projects/<name>/plan/section-plan.json` + a human-readable summary with thumbnails for approval.

## 5. Skill 2: Section Reverse-Engineer

**Input:** section plan. **Output:** one verified section spec per section. Full field list: [SECTION-SPEC.md](SECTION-SPEC.md).

1. **Deep capture** at 1440 / 1024 / 768 / 390 px: DOM subtree, bounding boxes, computed styles per node, fonts, colors (with contrast), spacing rhythm, grid/flex structure.
2. **Tokens**: collapse raw values into scales (spacing, type, radius, shadow, color roles).
3. **Accessibility**: a11y tree, landmarks, heading order, names/labels, focus order (Tab walk), contrast ratios, reduced-motion behaviour. Source *defects* are recorded and **fixed in the spec** (the output must be WCAG 2.2 AA even if the source isn't).
4. **Interactions**: hover/focus/active/pressed states (style deltas per state), scroll-triggered effects (sample transforms/opacity across scroll positions), `document.getAnimations()` for durations, delays, easings, staggers; carousels, accordions, tabs, sticky behaviour.
5. **Content slots**: which elements are content, with max/ideal lengths, media aspect ratios.
6. **Verify**: generate a neutral (grey-box, placeholder text) rebuild from the spec, screenshot at each breakpoint, pixel-diff layout against the source. Loop until layout diff < threshold (default 3% at each breakpoint) or flag for review. This rebuild is internal-only; it is never shipped.
7. Store the spec in the library (`upsert_section` with the passing verify report → `verified`).

## 6. Build

- **Design-system synthesis** is what keeps a site built from 5 sources from looking stitched together: derive one token set from the brand (color roles, type pairing, spacing base, radius, motion curve) and **map every spec onto it**, keeping each section's *structure and interaction pattern* while replacing its visual values.
- Components are generated per spec, then composed per page, then filled with brief content.
- QA gate (must pass to finish): axe = 0 serious/critical, full keyboard path, Lighthouse a11y ≥ 95 / perf ≥ 90, no horizontal overflow at 320–1920 px, `prefers-reduced-motion` honoured.

## 7. RAG & anti-repetition (summary)

Full detail in [RAG.md](RAG.md).
- Every captured section is stored once with its spec, screenshots, feature vectors and the agent's rubric score → research reuses it without re-crawling or re-scoring.
- Every build records which sections it used and a **site fingerprint** (section archetype sequence + layout embedding + token profile).
- Retrieval penalises recently used / frequently used sections and source sites, and uses MMR so chosen sections differ from each other.
- A new build must be at least a minimum distance from every previous fingerprint; if not, research swaps sections until it is.
- Specs are parametric, so even a reused archetype changes through brand tokens and *variation operators* (mirror, re-grid, media swap, density change, motion swap).

## 8. Legal & ethics guardrails

- Template designs, copy, imagery and fonts belong to their creators. The agent studies **structure and behaviour**; it never ships source copy, images, logos, icons or licensed font files, and it always recombines sections from multiple sources and re-skins them.
- Crawl politely: respect robots.txt and Framer's terms, rate-limit, cache everything (that's the library's job), identify the crawler with a generic user agent.
- Keep source URLs in specs for attribution and takedown.

## 9. Milestones

| # | Milestone | Done when |
|---|---|---|
| M0 | Repo + plan | This document, schemas, skill/agent drafts pushed |
| M0.5 | Design standard + image checks | design-principles, rich skill references, image-audit skill and working checker (done) |
| M1 | Capture engine | `sf capture crawl / segment / section / verify / diff`, tested on local fixtures and live Framer templates (done) |
| M2 | Library + MCP | `section-library` MCP (search_sections, get_spec, upsert_section, rate_section, check_novelty, record_usage, coverage_report) on local data, tested in-process and over stdio, smoke-tested with live Framer crawls (done) |
| M3 | Design Research skill | `sf research` turns a brief into slots, searches the library, crawls only while slots have gaps, and writes a schema-valid section plan + approval doc; run live on `examples/briefs/paceline.json` from an empty library (done) |
| M3.5 | Colour Palette skill | `sf palette` researches palettes (Design Seeds feed, library templates, user-saved pins), scores them against the brief's tone and writes WCAG-checked colour roles; run live on Paceline (done) |
| M4 | Reverse-Engineer skill | `sf spec run` captures each section, builds a schema-valid spec and verifies it with a grey-box rebuild + wireframe diff; 20 live Framer sections from 9 templates (nav, hero, logos, about, features, process, stats, testimonials, integrations, pricing, FAQ, CTA, footer) pass at all 4 breakpoints in one run, first round (worst: edge 0.05 %, tile 14 %, SSIM 0.992 vs 1 % / 20 % / 0.98) (done) |
| M5 | Builder | `sf build` covers the scaffold (Next 16 static export, Tailwind 4, Motion), design-system synthesis from the palette and specs, per-section build briefs, design review, the QA gate and the usage record. Paceline was built end to end: 14 sections from 7 sources, product UI in HTML. The gate passes all 16 checks (axe 0, full keyboard path, no overflow 320–1920, reduced motion and no-JS clean, no source copy) with Lighthouse 100 on all four categories, mobile and desktop (LCP 0.9 s, CLS 0). Whiskerwood (pet shop with 10 approved generated photos, `sf image-audit export`) passes the same gate (done) |
| M6 | Diversity + evals | 10 briefs in the same category → pairwise fingerprint distance above threshold; human review rubric |
| M7 | Hosting | Runs as a hosted agent; library as remote MCP |

## 10. Open questions

1. ~~Generated-site stack~~: decided, Next.js (agent in Python).
2. ~~Embeddings provider~~: local feature vectors for now (see RAG.md); revisit hosted multimodal embeddings if text-to-look search is needed.
3. Should the user approve the section plan before reverse-engineering starts (default: yes)?
4. Novelty threshold and how far back to compare (all builds, or per client)?
