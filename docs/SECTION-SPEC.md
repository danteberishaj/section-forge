# Section Spec: "down to the dot"

A section spec is the output of the Reverse-Engineer skill and the input to the builder. JSON Schema: [`schemas/section-spec.schema.json`](../schemas/section-spec.schema.json).

| Block | What is captured | How |
|---|---|---|
| `source` | URL, template, creator, selector, capture time | Crawl metadata |
| `archetype` | `hero-split`, `bento-4`, `pricing-3`, … + tags | Model classification of screenshot + outline |
| `layout` | Per breakpoint (1440/1024/768/390): container width, columns, gaps, grid/flex tree, alignment, section padding, element boxes (x, y, w, h relative to section) | `getBoundingClientRect`, computed `display/grid/flex` |
| `tokens` | Color roles (bg, surface, text, muted, accent, border) with hex + contrast; type styles (family, weight, size, line-height, tracking, case) mapped to a scale; spacing scale; radius; shadows; blur | `getComputedStyle` per node, clustered into scales |
| `elements` | Tree of nodes: role, tag, token refs, box per breakpoint, content slot ref | DOM walk, pruned of wrappers with no visual effect |
| `interactions` | Per element: `hover` / `focus-visible` / `active` style deltas; scroll effects (property curves over scroll progress); entrance animations (duration, delay, easing, stagger); widgets (carousel, accordion, tabs, marquee, sticky) with behaviour | Forced pseudo-states via CDP, scroll sampling, `document.getAnimations()` |
| `accessibility` | Landmark, heading levels, accessible names, focus order, contrast results, reduced-motion behaviour, `issues[]` found in source + `fixes[]` applied in spec | Playwright a11y snapshot, Tab walk, axe-core |
| `content_slots` | Slot id, type (heading, body, CTA, image, video, logo, stat, quote), count, min/ideal/max length, media aspect ratio | Derived from elements + text metrics |
| `content_slots` (media) | Image role, aspect per breakpoint, rendered width per breakpoint, `min_width_px` (largest × 2), `object-fit`, focal point, text overlay, art direction | Image metadata + visual review; checked against the user's files by `image-audit` |
| `ratios` | Proportions that carry the look (type scale, heading/body, padding/container, media/text) | Derived from measurements |
| `critique` | Why it works (preserve), what to improve, re-skin risks | Review against `docs/design-principles.md` |
| `assets` | Kinds of media used (never the files themselves) | Recorded as descriptions only |
| `verification` | Grey-box diff per breakpoint, status `passed` / `needs-review`, rounds | `sf spec verify`: grey-box from the spec → wireframe → edge map, worst tile and SSIM against the source wireframe |

## Rules

- Values are stored **both raw and as token references**, so the builder can re-skin (token refs) while keeping proportion (raw ratios).
- Fonts are recorded by metrics (x-height, width class, category) so the builder can pick a licensed or open substitute.
- Accessibility fixes are part of the spec, not an afterthought: a section with an unfixable issue can't reach `passed`.
- Motion always has a `reduced` variant (usually opacity-only or none).
