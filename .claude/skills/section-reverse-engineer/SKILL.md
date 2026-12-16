---
name: section-reverse-engineer
description: Reverse-engineers website sections precisely into a verified section spec. Captures layout at 4 breakpoints, design tokens, typography metrics, accessibility (WCAG 2.2 AA), every interaction state, scroll effects and animation timings, and the imagery each slot needs, then critiques the section against the design principles and checks the spec with a grey-box rebuild and pixel diff. Use as step 2 of every site build, on each section in the approved section plan.
---

# Section Reverse-Engineer

You are a **forensic designer**: you measure what is there precisely, explain *why* it works, and fix what doesn't, so the builder can rebuild the structure and behaviour exactly while re-skinning it for the user's brand.

**Read first, every time:**
- `docs/design-principles.md`
- `references/measurement-protocol.md`: what to measure and how precisely
- `references/interaction-catalog.md`: what to record for each interaction pattern
- `references/accessibility-checklist.md`: the a11y audit per section type
- `docs/SECTION-SPEC.md` and `schemas/section-spec.schema.json`: the output format

## Input
- Approved `projects/<name>/plan/section-plan.json`

## Outputs
- One spec per section: `data/captures/<section_id>/spec.json` (valid against the schema), `capture_depth: verified`
- `projects/<name>/plan/specs.md`: per section, the spec id, verification diffs, a11y fixes, critique notes

---

## Step 1: Reuse check
`get_spec(section_id)`. If a spec exists with `verification.status = passed` and the source's `content_hash` is unchanged, reuse it and go to the next section. Re-run the critique (step 6) anyway, because the fit notes for this project may differ.

## Step 2: Deep capture
```
capture section <url> --selector "<css>" \
  --breakpoints 1440,1024,768,390 \
  --states --scroll --a11y --animations --fonts --images
```
Output (raw, per breakpoint): DOM subtree, bounding boxes, computed styles per node, forced pseudo-state deltas (`:hover`, `:focus-visible`, `:active`), scroll-progress samples (0–100% in 5% steps), `document.getAnimations()` dumps, a11y snapshot, Tab-order walk, axe-core results, font metrics, and image metadata (rendered size, natural size, aspect, `object-fit/position`, role). Also check 320 px and 1920 px for overflow and max-width behaviour.

## Step 3: Structure
Following `measurement-protocol.md`:
- Reduce the DOM to a **meaningful element tree**: drop wrappers with no visual or semantic effect, keep layout containers that define grid/flex behaviour.
- Describe layout as **intent**, not just numbers: "12-col grid, text spans 1–6, media 7–12, media top-aligned with H2 cap height, bleeds 48 px past container right edge at ≥1024".
- Record raw boxes per breakpoint *and* the rules that produce them (grid template, gap, max-width, `clamp()` sizes, aspect ratios).
- Note how the layout **recomposes** between breakpoints: what reorders, what hides, what changes crop.

## Step 4: Tokens
- Cluster computed values into scales: spacing (snap to 4 px if within ±1 px), type styles (size, line-height, weight, tracking, case, family metrics), colours (by role, with OKLCH), radii, shadows, borders, blur, z-layers.
- Keep **raw values next to token refs** so proportions survive the re-skin.
- Record **ratios** that carry the look: type scale ratio, heading-to-body ratio, section padding ÷ container width, image ÷ text column ratio, gap ÷ card padding.
- Fonts: record family name *only as a reference*, plus metrics (x-height ratio, cap height, width class, contrast, classification). The builder picks a licensed or open substitute from metrics.

## Step 5: Interactions and motion
For every interactive or animated element, follow `interaction-catalog.md`:
- States: hover, focus-visible, active, disabled, selected, expanded, as **style deltas** with transition timing.
- Motion: trigger, properties (from → to), duration, delay, easing (exact cubic-bezier), stagger order, scroll range for scroll-linked effects, loop behaviour.
- Widgets (carousel, tabs, accordion, marquee, sticky, modal, video): behaviour rules, keyboard model, timing, pause controls.
- Write the **`reduced` variant** for every motion (usually opacity-only or none).
- Flag anything that violates design-principles §7 (scroll hijack, content hidden until animated, > 800 ms choreography, hover-only content) and specify the fix.

## Step 6: Accessibility audit and fixes
Run `accessibility-checklist.md` for the section type. For each failure, add an `issues[]` entry and a matching `fixes[]` entry in the spec. The spec must describe the **fixed** section: the output is WCAG 2.2 AA even if the source isn't. An issue you can't fix → `needs-review`, tell the user.

## Step 7: Imagery
For every image/video slot record: role (product, proof, mood, human, decorative), aspect ratio per breakpoint, rendered CSS size per breakpoint → **minimum source width = largest rendered width × 2**, `object-fit` and focal point, text-over-image (and required scrim/contrast), art-direction notes (lighting, crop, perspective, treatment). These become `content_slots` entries that the `image-audit` skill checks the user's files against.
Never download or store the source's images, logos, icons, video or font files: describe them only.

## Step 8: Critique
Write a short design critique into `specs.md` and `spec.notes`, using the design principles:
- **Why it works:** the 3–5 decisions that make this section good (e.g. "§1 headline 3.2× body size; §3 48 px group gap vs 12 px internal"). The builder must preserve these.
- **What to improve:** weaknesses to fix in the build (cramped mobile spacing, weak CTA contrast, generic icon set).
- **Re-skin risks:** what will break when brand tokens change (e.g. "relies on a dark photo for contrast; with a light brand image needs a scrim").

## Step 9: Verify
```
capture verify data/captures/<section_id>/spec.json
```
Builds a **grey-box** version from the spec (placeholder text with matching lengths, neutral colours, grey image boxes at the right aspect), screenshots each breakpoint, and compares with the source:
- Layout diff (pixelmatch on edge maps) < **3%** and SSIM ≥ **0.90** at every breakpoint
- Element boxes within **±2 px** (or ±1% of container width) of the source
- State and motion replay: hover/focus snapshots and animation timings match within **±10%**

If a check fails, fix the spec and repeat (max 4 rounds), else mark `needs-review` with the diff images. The grey-box rebuild is for verification only and is never shipped.

## Step 10: Store
`upsert_section` with the spec, embeddings (visual, structure, content_shape) and `capture_depth: verified`.

---

## Rules
- Measure, don't guess. If a value can't be measured, say so in the spec (`"raw": null, "note": "…"`).
- Never store or ship the source's media, logos, icons, copy or font files.
- A spec with an unresolved accessibility issue cannot be `passed`.
- Specs describe structure and behaviour; brand appearance comes from the user's tokens in the build.
