---
name: design-research
description: Picks website sections for a new build. Searches the Section Library first, crawls Framer marketplace Featured / Top-rated templates only to fill gaps, selects a varied mix from several source sites, and writes a section plan explaining how the user's content and product fit each section. Use as step 1 of every site build, before section-reverse-engineer.
---

# Design Research

## Inputs
- `projects/<name>/brief.json` (validates against `schemas/content-brief.schema.json`)

## Output
- `projects/<name>/plan/section-plan.json` (validates against `schemas/section-plan.schema.json`)
- `projects/<name>/plan/section-plan.md`: human summary with a thumbnail per section

## Steps

1. **Derive slots.** For each page in the brief, list the slots needed in order. For each slot write its *content shape*: item count, copy lengths, media type, and the job the slot does (convince, explain, prove, convert).
2. **Library first.** For each slot call `search_sections` (library MCP) with the content shape, brand mood and `project_id`. Never crawl before searching.
3. **Fill gaps only.** Call `coverage_report`. For slots with fewer than 6 eligible candidates, or stale candidates, run a targeted crawl:
   - `capture crawl --source framer-marketplace --list featured,top-rated --category <category> --max-templates 5`
   - This shallow-captures each template's sections (screenshot, outline, archetype) and upserts them. Then search again.
   - Respect robots.txt and rate limits; the crawl budget is capped per run.
4. **Select.** One candidate per slot, satisfying:
   - ≥ 3 distinct source sites per page; no source site > 40% of the plan
   - adjacent sections differ in archetype and visual rhythm
   - `check_novelty` passes (if it fails, swap the section contributing most to the similarity; max 5 rounds, then report)
5. **Fit notes.** For each chosen section write how the user's content maps onto it: slot → content, length vs. capacity, needed structural changes and which variation operators to apply (`mirror`, `re-grid`, `media-swap`, `density`, `motion-swap`, `surface`).
6. **Present** `section-plan.md` to the user for approval before handing off to `section-reverse-engineer`.

## Don'ts
- Don't pick a whole template's section sequence.
- Don't plan to reuse source copy, images, logos or font files.
- Don't pick a section just because it is pretty: every pick needs a fit note tied to the brief.
