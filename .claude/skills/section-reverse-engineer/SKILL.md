---
name: section-reverse-engineer
description: Reverse-engineers website sections precisely (layout at 4 breakpoints, design tokens, accessibility, hover/focus/scroll interactions and animation timings) into a verified section spec, checked by a grey-box rebuild and pixel diff. Use as step 2 of every site build, on each section in the approved section plan.
---

# Section Reverse-Engineer

## Input
- Approved `projects/<name>/plan/section-plan.json`

## Output
- One spec per section in the library (`data/captures/<section_id>/spec.json`, validates against `schemas/section-spec.schema.json`), `capture_depth: verified`
- `projects/<name>/plan/specs.md`: list of spec ids with verification results

## Steps (per section)

1. **Reuse.** `get_spec(section_id)`: if it exists with `verification.status = passed` and the source hasn't changed, skip to the next section.
2. **Deep capture.** `capture section <url> --selector "<css>" --breakpoints 1440,1024,768,390 --states --scroll --a11y --animations`
   Gives DOM subtree, boxes, computed styles, forced `:hover` / `:focus-visible` / `:active` style deltas, scroll-progress samples, `getAnimations()` data, a11y snapshot, Tab order and axe results.
3. **Write the spec** from the raw capture (see `docs/SECTION-SPEC.md`):
   - cluster raw values into token scales; keep raw values next to token refs
   - name content slots with min/ideal/max lengths and media aspect ratios
   - describe each interaction precisely: trigger, properties, from/to, duration, delay, easing, stagger, and a `reduced` variant
   - list accessibility issues in the source and the fix applied in the spec (contrast, missing names, heading order, focus traps, motion)
4. **Verify.** `capture verify <spec.json>` builds a grey-box version (placeholder text, neutral colors, no source assets), screenshots each breakpoint and diffs layout against the source capture. If diff > 3% at any breakpoint, fix the spec and repeat (max 4 rounds), else mark `needs-review` with the diff images.
5. **Store.** `upsert_section` with the spec and embeddings.

## Rules
- The grey-box rebuild is for verification only and is never shipped.
- Never download or store the source's images, logos, icons, videos or font files: record descriptions and metrics only.
- A spec with an unresolved accessibility issue cannot be `passed`.
