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

## Steps 2–9 in one command
```
uv run sf spec run --plan projects/<name>/plan/section-plan.json     # or: uv run sf spec run <section_id> …
```
For each section it captures (step 2), builds `spec.json` (steps 3–7, machine part), verifies it (step 9) and stores it
(step 10). Re-run with `--recapture` to ignore an existing capture. Single steps: `sf spec build <capture_dir>`,
`sf spec verify <capture_dir>`, `sf spec validate <spec.json>`. The command does the measuring; **you** still write the
layout intent (step 3), check motion against §7 (step 5), resolve a11y issues (step 6), add art direction (step 7) and
write the critique (step 8) into the generated spec.

## Step 2: Deep capture
```
uv run sf capture section <url> -s "<css>"            # selector from the crawl's sections.json
```
Defaults: breakpoints 1440,1024,768,390 at DPR 2; states, motion, a11y and 320/1920 stress checks on (`--no-states`, `--no-motion`, … to skip). Writes `data/captures/<id>/capture.json` + `screenshots/<bp>.png`:
- **Per breakpoint:** meaningful element tree (pass-through wrappers dropped) with boxes relative to the section, non-default computed layout/visual/text styles, line counts, image/video/SVG metadata (natural size, `object-fit/position`, srcset), elements hidden at that width, fonts used and loaded, aria snapshot, and a token summary (colours by role, type styles, type scale ratios, spacing snapped to 4 px, radii, shadows, text contrast with translucent backgrounds composited).
- **States (1440):** hover deltas with *measured* timing (works for JS/Framer Motion hovers whose CSS transition says `0s`), CSS transition declarations, forced `:active` deltas.
- **A11y (1440):** keyboard Tab order through the section with `:focus-visible` style deltas, axe-core violations and incomplete checks.
- **Motion (1440):** entrance effects (scrolls in like a reader and samples every 40 ms: from → to, start, duration and a progress curve to fit easing), scroll-linked effects (11 samples from entering to leaving the viewport; loops excluded), and every CSS/WAAPI animation with exact keyframes, duration, delay, easing and iterations.
- **Stress:** overflow at 320 px (with screenshot) and 1920 px.
- **Wireframe (per breakpoint):** `screenshots/wire-<bp>.png`, the section with text replaced by ink blocks (content box
  in the text colour), raster media by flat grey, SVG and full-section backdrops by outlines; solid fills and borders
  are redrawn from the measured boxes (so composited-layer pixel snapping can't move them); gradients, radii, shadows
  and painted `::before/::after` stay; masks and gradient-clipped text are stripped; ink and media are clipped to their
  ancestors' overflow. Everything outside the section is hidden. This is what
  step 9 compares against, so verifying never re-crawls the source.

Each breakpoint is extracted and screenshotted **frozen** (timers, rAF and CSS/WAAPI animations paused) and already
scrolled where the element screenshot will scroll, so tree, screenshot and wireframe show the same frame even on
sections that animate forever or reveal on scroll.

Not captured yet: font metrics (x-height, cap height) and `:disabled`/`[aria-expanded]` states. Measure those from the screenshots and DOM when the section needs them.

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
`sf spec run` does this; on its own: `uv run sf spec verify data/captures/<id>`.
It renders a **grey-box** of the spec at every breakpoint (each recorded element absolutely positioned at its box with
its recorded colours, borders, radii, shadows and opacity, placeholder text, neutral media boxes, painted pseudo-elements
with their transforms), runs the same wireframe script on it and diffs it against the source's wireframe. It writes
`verify/greybox-<bp>.html`, `verify/wire-<bp>.png`, `verify/diff-<bp>.png` and `verify/verify-report.json`.
Pass criteria, every breakpoint (edges may move 1 CSS px):
- layout-edge mismatch ≤ **1%** of edge pixels over the whole section,
- worst 48×48 CSS px tile ≤ **20%** (whole-image numbers hide one moved or missing element in a big section),
- SSIM ≥ **0.98**, and section size within 2 px.

A 4 px nudge, a dropped element, a wrong radius or a wrong background each fail (tested).

**What this proves:** the spec recorded every visible element of the section, with the right box, colour and shape at
each breakpoint. **What it does not prove:** that the flex/grid rules alone reproduce those boxes. The builder
recreates layout from the rules in `layout.<bp>.structure`, and the QA gate compares the built section with
`sf capture verify` against the same source capture.

If it fails, `sf spec run` re-captures once (late content, animations). Still failing → `needs-review`: open
`diff-<bp>.png` and `greybox-<bp>.html`, fix the cause (often an element the capture missed, or a source that changes
between frames), and never loosen the thresholds to make a section pass. The grey-box is never shipped.

## Step 10: Store
- After step 2: `upsert_section(capture_dir=data/captures/<id>, archetype=<slot>)` → the section becomes `captured`, gains motion/type tags and gets vectors.
- After step 9 passes: `upsert_section(section_id, verify_report=<capture>/verify/verify-report.json, spec_path=<spec.json>)` → `verified`. A failed report is not marked. (`sf spec run` does both.)

---

## Rules
- Measure, don't guess. If a value can't be measured, say so in the spec (`"raw": null, "note": "…"`).
- Never store or ship the source's media, logos, icons, copy or font files.
- A spec with an unresolved accessibility issue cannot be `passed`.
- Specs describe structure and behaviour; brand appearance comes from the user's tokens in the build.
