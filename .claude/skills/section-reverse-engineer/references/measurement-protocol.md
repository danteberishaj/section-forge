# Measurement Protocol

How to turn a live section into numbers the builder can trust.

## Viewports
| Name | Width × height | DPR | Why |
|---|---|---|---|
| desktop | 1440 × 900 | 2 | Main design width |
| laptop | 1024 × 768 | 2 | Where grids usually collapse |
| tablet | 768 × 1024 | 2 | Portrait tablet |
| mobile | 390 × 844 | 3 | Current median phone |
| stress-small | 320 × 640 | 2 | Overflow check only |
| stress-large | 1920 × 1080 | 1 | Max-width check only |

Wait for: fonts loaded (`document.fonts.ready`), images decoded, network idle, entrance animations finished (or captured separately). Disable cursor blink and smooth scrolling.

## Per element
- **Box:** `getBoundingClientRect()` relative to the section's top-left, rounded to 0.5 px.
- **Layout:** `display`, `position`, grid template/areas/gap, flex direction/wrap/gap/justify/align, `max-width`, `aspect-ratio`, `overflow`, `z-index`, `transform`.
- **Box model:** padding, margin, border (width, style, colour), radius per corner, `box-shadow`, `outline`.
- **Text:** family stack, rendered family (via `document.fonts` check), size, weight, line-height (px and ratio), letter-spacing (px and em), `text-transform`, `text-wrap`, `font-feature-settings`, `font-variant-numeric`, colour, measure in characters (`width / average char width`), number of rendered lines.
- **Colour:** computed colour, background (resolve stacked backgrounds and gradients), opacity, `mix-blend-mode`, `backdrop-filter`.
- **Media:** natural size, rendered size, `object-fit`, `object-position`, `srcset/sizes` presence, loading attributes, role guess.

## Deriving rules from numbers
- If a value changes linearly between breakpoints, test intermediate widths (e.g. 1200, 900, 600) and fit a `clamp(min, base + k·vw, max)`.
- If boxes sum to the container width with equal gaps, it is a grid: derive the column count and span.
- Snap spacing within ±1 px to the 4 px scale; record any off-scale value as intentional only if it repeats.
- Detect **optical adjustments**: icons nudged off-centre, negative margins on display text, hanging punctuation. Record them; they matter.
- Detect **baseline alignment**: compare text baselines across columns (`y + ascent`).

## Token clustering
- Colours: cluster in OKLCH (ΔE < 2 → same token). Assign roles by usage (largest area → `bg`, body text → `text`, CTA fill → `accent`…). Compute contrast for every text/background pair actually rendered.
- Type: group by (size, weight, line-height, tracking); name by role (display, h1, h2, h3, body-lg, body, caption, label, button). Compute the scale ratio between consecutive sizes.
- Spacing: histogram of all gaps/paddings → the scale.
- Radii/shadows: list distinct values; usually 2–3 of each.

## Precision targets
- Boxes ±2 px or ±1% of container width
- Font sizes exact; line-height ±0.02 ratio; tracking ±0.005 em
- Colours exact hex (ΔE < 1)
- Durations ±10%; easings as exact `cubic-bezier` from `getAnimations()` / computed `transition-timing-function`

## Don't
- Don't record hashed class names or framework internals (`framer-1x2y3z`). Describe intent.
- Don't measure while animations are mid-flight unless that's what you're capturing.
- Don't trust a single breakpoint for any rule.
