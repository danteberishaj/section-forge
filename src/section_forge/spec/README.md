# section_forge.spec

Turns a deep capture into a section spec (`schemas/section-spec.schema.json`) and proves the spec is complete with a
grey-box rebuild. Used by the `section-reverse-engineer` skill: `uv run sf spec …`.

| Command | Does |
|---|---|
| `run [ids…] [--plan section-plan.json] [--recapture] [--out summary.json]` | For each library section: capture (or reuse one with wireframes) → `spec.json` → verify → `verified` in the library. Re-captures once if verify fails. Exit 1 if any section needs review |
| `build <capture_dir> [--archetype …]` | `spec.json` from `capture.json`, no verify |
| `verify <capture_dir>` | Grey-box + wireframe diff for an existing `spec.json` |
| `validate <spec.json>` | Schema check |

## Modules

| File | Role |
|---|---|
| `build.py` | capture → spec: per-breakpoint layout (container, padding, columns, background, sub-pixel origin, compact structure tree with layout + paint styles, boxes, hidden elements), tokens (colours by role, type styles with family as reference + category, spacing, radii, shadows), element tree with `{raw, token}` styles, interactions (hover/active/focus-visible deltas with measured timing; entrance motion grouped per element with easing fitted to standard curves, stagger detection and a reduced variant; scroll-linked; CSS/WAAPI animations; marquee/sticky/accordion/tabs/video/carousel widgets), accessibility (headings, focus order, contrast against the right threshold, issues each paired with a fix), content slots (text slots with length ranges, media slots with aspect per breakpoint, rendered widths, min source width = 2×, fit, focal point, overlay, role), ratios and tags |
| `greybox.py` | spec → `greybox-<bp>.html`: every element absolutely positioned at its recorded box with its colours, borders (explicit per side), radii, shadows, opacity, clipping and painted pseudo-elements with their transforms; text as placeholder, media as neutral boxes |
| `check.py` | Renders each grey-box at the capture's DPR, wireframes it with `capture/js/wireframe.js`, compares with the source's `wire-<bp>.png` |
| `pipeline.py` | Library row → capture → ingest → build → verify → spec.json → `mark_verified` |

## What is never in a spec

The source's words (text is length + line count), alt text and labels (length only), URLs and file names of images,
video, links and fonts. Font families are kept only as a reference for picking a licensed substitute. Tested in
`tests/test_spec.py`.

## Verification

Source and grey-box are drawn by the same wireframe script, so a complete spec matches closely. Pass, per breakpoint
(edges may move 1 CSS px): layout-edge mismatch ≤ 1 %, worst 48×48 CSS px tile ≤ 20 %, SSIM ≥ 0.98, size within 2 px.
The same 1 CSS px applies at the image frame: an edge within it of the border can have its counterpart just outside
the other image (sub-pixel clip rounding), so that band isn't judged; edges further in are.
Negative controls (a 4 px move, a dropped element, a wrong radius, a wrong background) all fail.

Scope: this proves the spec recorded every visible element with the right box, colour and shape at each breakpoint.
It does not prove the flex/grid rules alone reproduce the boxes; the builder's QA gate checks that by capturing the
built section with `sf capture verify`.

Fixes found on live Framer sections, kept in the capture engine:
- boxes kept on Chrome's 1/64 px layout grid, and the grey-box root placed at the source's sub-pixel origin;
- painted `::before/::after` (offset "3D" button edges, connector ticks, dividers, masked icons) captured as nodes;
- rotated / scaled / skewed elements keep a pre-transform box (`pre`) plus their transform; in the grey-box a
  transformed container's children sit beside it in a group carrying its opacity/filter, so nothing is transformed twice;
- compositing-only transforms (a flat perspective `matrix3d`, `translateZ(0)`) replayed (`layer`);
- clipping wrappers (`overflow` not visible: marquee viewports, collapsed panels) kept in the tree; the wireframe clips
  ink and media to their ancestors' overflow boxes inside the section;
- `background-repeat / clip / origin` and mask properties recorded; masks and text-clipped gradients stripped in the
  wireframe (ink stands for text, outlines for icons);
- the wireframe draws solid fills and borders itself from the measured boxes, because Chrome snaps native paint relative
  to composited layers (paused animations, perspective) and the same box can land a device pixel or two apart;
- effective background only from ancestors that actually cover the section;
- the wireframe isolates the section from the page: ancestors lose borders, shadows, pseudos and background images,
  are made transparent, and the page takes the section's recorded background, so the sub-pixel row above a section
  at y = …n.97 doesn't show the neighbouring page;
- each breakpoint captured frozen (Playwright clock + paused animations) and scrolled the way the element screenshot
  will scroll, so loops and scroll-linked reveals don't change between extraction and screenshots;
- `sf spec run` captures in a child process with an 8-minute limit (killed and retried once): a live page can stall a
  capture indefinitely.
