---
name: image-audit
description: Checks images at three points of a build. Fit mode checks the user's images against what planned sections need (resolution, aspect ratio, sharpness, weight, consistency, palette harmony, rights). Pre-build mode prepares and approves the final asset set. Rendered mode checks the built site's images in the browser (alt text, sizing, srcset, lazy-loading, LCP priority, layout shift, text contrast over images). Use from design-research (fit), before building components (pre-build), and in the QA gate (rendered).
---

# Image Audit

Images decide whether a site looks premium or cheap more than any other single factor. This skill makes sure every image **has a job, fits its slot, looks right next to its neighbours, loads fast and is accessible**.

**Read first:** `docs/design-principles.md` §6 (imagery), §8 (accessibility), §12 (performance), and `references/image-checklist.md`.

**Tools** (Python, in `src/section_forge/image_audit/`, see its README):
- `uv run sf image-audit files <files|dirs> [--manifest m.json] [--palette "#hex,…"] [--stage export] [--json]`: file-level checks
- `uv run sf image-audit export <manifest> <out>`: pre-build export (AVIF + WebP per role budget, sRGB, metadata stripped) plus `images.json` and `image-manifest.export.json`
- `uv run sf image-audit rendered <url> [--widths 390,768,1024,1440] [--json]`: opens the built page in Chromium at each width and runs the in-page checker (`rendered_audit.js`)

---

## Mode 1: Fit (called by design-research, step 6)

**Input:** the user's assets folder + the image needs of candidate sections (`content_slots` of type image/video/logo with aspect, min width, role, art direction).

1. Write a manifest (`projects/<name>/plan/image-manifest.json`, schema `schemas/image-manifest.schema.json`) that maps each user file to its intended slot with `min_width`, `aspect`, `role`, `text_overlay`.
2. Run `uv run sf image-audit files --manifest … --palette "<brand colours>" --json > plan/image-audit.json`.
3. **Look at every image yourself** (open the files) and judge what the script can't:
   - Does it do the slot's job (shows the product / proves the claim / sets the mood)?
   - Is the subject clear at the rendered size, especially at 390 px?
   - Is the focal point compatible with the slot's crops at every breakpoint? Record `focal_point` (x, y in 0–1).
   - Art-direction consistency across the set: lighting, colour grade, perspective, background, treatment. Flag outliers.
   - Clichés (§6), visible watermarks, embedded text that should be live text, faces cut awkwardly, outdated UI in screenshots.
4. Write `plan/image-report.md`: per slot ✅ fits / ⚠️ fixable (crop, upscale ≤ 1.5×, re-export, colour-grade) / ❌ missing or unusable, plus options for each ❌:
   - choose a section variant that doesn't need the image
   - capture real product screenshots (preferred for SaaS)
   - ask the user to supply/shoot it
   - generate it (**only with the user's explicit approval**, and labelled as generated in the manifest)
   - typographic or abstract treatment
5. Feed scores back into the rubric (criterion 6, imagery dependency).

## Mode 2: Pre-build (called by site-builder before components)

1. Apply the fixes agreed in fit mode: crops per breakpoint (art direction), focal points, colour harmonisation if needed (gentle grade toward the brand palette, never altering product UI colours).
2. Export the final set with `uv run sf image-audit export plan/image-manifest.json app/public/images`: AVIF + WebP, widths `[480, 768, 1024, 1440, 1920, 2560]` capped at the source width and the image's `max_width`, sRGB, **metadata stripped** (EXIF/GPS removed). Quality steps down to a floor to meet the role's weight budget; a width that still can't meet it is dropped, never shipped over budget. SVG for logos/icons (optimised, `currentColor` where monochrome).
3. Re-run `sf image-audit files --manifest plan/image-manifest.export.json --stage export`; every file must pass weight budgets. Never loosen a budget to make a file pass.
4. Write alt text for each image from its job in context (not "image of…"; decorative → `alt=""`). Store it in the manifest.
5. Confirm rights for every file (`owned`, `licensed` with licence reference, `generated`, `user-supplied`). Anything unknown is ❌ until the user confirms. Never use any image taken from a source template.

## Mode 3: Rendered (called in the site-builder QA gate)

For each page, `uv run sf image-audit rendered <url>` checks 390, 768, 1024 and 1440 px at DPR 2:
1. It loads the page, scrolls to the bottom in steps (to trigger lazy loading) and back to the top.
2. It runs `rendered_audit.js` in the page and collects the JSON report.
3. Fix every `fail`, review every `warn`:
   - missing/empty-meaningful alt, broken images
   - under-resolved (natural < rendered × DPR) or heavily oversized (> 2.5×) images
   - missing `width`/`height` or `aspect-ratio` (layout shift)
   - LCP image lazy-loaded or without `fetchpriority="high"`; above-the-fold images lazy
   - missing `srcset`/`sizes` on large images
   - text over images below contrast thresholds (verify with a screenshot of the worst crop)
   - decorative SVG without `aria-hidden`
4. Re-run until there are no fails. Attach the final report to the QA summary.

## Never
- Ship placeholders, lorem images, or any image/logo/icon/video from a source template.
- Upscale more than 1.5× (it shows). Find a better source or change the slot.
- Put important text inside images.
- Generate images without the user's approval.
