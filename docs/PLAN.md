# Section Forge — Plan

## 1. Goal

Given a **content brief** (product, audience, copy, brand assets, pages needed), produce a production-quality frontend web app whose sections are:

1. **Sourced** from high-quality reference designs (Framer marketplace *Featured* and *Top rated* templates), chosen to fit *this* content.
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
│     ├─ section-reverse-engineer/ # SKILL.md + references/ (measurement, interactions, a11y)
│     └─ image-audit/              # SKILL.md + references/ (image checklist)
├─ docs/design-principles.md       # the design standard all skills use
├─ packages/
│  ├─ capture/      # Playwright: crawl, segment, extract, record interactions, screenshot, diff
│  ├─ image-audit/  # file-level (sharp) + rendered (in-page) image checks — working
│  └─ library/      # RAG store + MCP server (search_sections, get_spec, record_usage, …)
├─ schemas/         # JSON Schemas: content brief, section spec, section plan
├─ templates/app/   # base scaffold for generated sites
├─ data/            # local library (gitignored): sqlite db, vectors, screenshots
└─ projects/        # generated sites (gitignored, each its own repo)
```

### Runtime

- **Harness:** Claude Code / Claude Agent SDK. Skills are `SKILL.md` folders; the library is an MCP server; capture is a CLI the skills call. This keeps it runnable locally first.
- **Model:** `claude-opus-5-5` for planning, spec writing and building; cheaper subagents (e.g. `claude-haiku-5-5`) for bulk section tagging / captioning during crawls.
- **Later (M7):** move to hosted agents (Claude Managed Agents) with the capture engine in the session container and the library as a remote MCP server.

### Tech choices (defaults, open to change)

| Concern | Default | Why |
|---|---|---|
| Capture | Playwright (Chromium) | Computed styles, a11y snapshot, Web Animations API, tracing, screenshots |
| Visual diff | pixelmatch + SSIM | Pixel-level and perceptual check of rebuilt sections |
| A11y audit | axe-core + Playwright keyboard walk | Automated + focus-order verification |
| Library store | SQLite (metadata) + LanceDB (vectors) | Local, zero-ops, file-based |
| Embeddings | Voyage multimodal (screenshot + spec text); local fallback | Search by look *and* by structure |
| Generated app | Vite + React + TypeScript + Tailwind + Motion | Fast, common, easy to port to Next.js |

## 4. Skill 1: Design Research

**Input:** content brief. **Output:** section plan.

1. **Derive slots** from the brief: for each page, an ordered list of needed slots (`hero`, `logo-cloud`, `feature-grid`, `bento`, `how-it-works`, `testimonials`, `pricing`, `faq`, `cta`, `footer`, …) with content shape (e.g. "3 features, short titles, one product screenshot").
2. **Query the library** per slot (`search_sections`) with the content shape + brand mood. Retrieval applies the diversity rules in [RAG.md](RAG.md).
3. **Coverage check:** if a slot has fewer than *N* (default 6) eligible candidates after diversity filtering, or the best candidates are stale (>90 days), run a **targeted crawl**: Framer marketplace Featured / Top-rated listing → template preview sites → segment into sections → shallow capture (screenshot + outline + archetype tag) → library.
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
7. Store spec + embeddings in the library (`status: verified`).

## 6. Build

- **Design-system synthesis** is what keeps a site built from 5 sources from looking stitched together: derive one token set from the brand (color roles, type pairing, spacing base, radius, motion curve) and **map every spec onto it**, keeping each section's *structure and interaction pattern* while replacing its visual values.
- Components are generated per spec, then composed per page, then filled with brief content.
- QA gate (must pass to finish): axe = 0 serious/critical, full keyboard path, Lighthouse a11y ≥ 95 / perf ≥ 90, no horizontal overflow at 320–1920 px, `prefers-reduced-motion` honoured.

## 7. RAG & anti-repetition (summary)

Full detail in [RAG.md](RAG.md).
- Every captured section is stored once with its spec, screenshots and embeddings → research reuses it without re-crawling.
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
| M1 | Capture engine | `capture section <url> --selector` outputs raw capture at 4 breakpoints incl. a11y + animations |
| M2 | Library + MCP | `search_sections`, `get_spec`, `record_usage`, `check_novelty`, `coverage_report` working on local data |
| M3 | Design Research skill | Produces a valid section plan from a sample brief, crawling only for gaps |
| M4 | Reverse-Engineer skill | Produces specs that pass the rebuild + diff loop on 20 sample sections |
| M5 | Builder | End-to-end: brief → running site passing the QA gate |
| M6 | Diversity + evals | 10 briefs in the same category → pairwise fingerprint distance above threshold; human review rubric |
| M7 | Hosting | Runs as a hosted agent; library as remote MCP |

## 10. Open questions

1. Generated-site stack: Vite + React (default) or Next.js / Astro?
2. Embeddings provider: Voyage (hosted) or fully local?
3. Should the user approve the section plan before reverse-engineering starts (default: yes)?
4. Novelty threshold and how far back to compare (all builds, or per client)?
