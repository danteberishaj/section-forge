# Design Principles

The standard every skill in Section Forge judges against: choosing sections (design-research), describing them (section-reverse-engineer), checking images (image-audit) and building (site-builder).

The principles draw on long-tested practice: Gestalt perception, Swiss/International grid systems, classical typography, Dieter Rams' "less but better", Nielsen's usability heuristics, the Laws of UX, WCAG 2.2, and modern product-site craft. Numbers are **defaults with a reason**: break one only when you can state the reason for breaking it.

---

## 0. The five questions (ask before any visual decision)

1. **What is the one thing this section must make the visitor understand or do?** If you can't say it in one sentence, the section has no job.
2. **What do they look at first, second, third?** Design that order on purpose.
3. **What can be removed without loss?** Remove it.
4. **Does it work for everyone?** Keyboard, screen reader, low vision, reduced motion, small screen, slow network.
5. **Would it be recognisably *this* brand with the logo covered?** If not, it's generic.

---

## 1. Visual hierarchy

- **One focal point per section, one primary action per view.** Secondary actions are visibly secondary (outline/ghost/link), never a second filled button of equal weight.
- Build hierarchy with these levers, **in this order of preference**: position → size → weight → colour/contrast → spacing → decoration. Reach for decoration (borders, badges, icons, gradients) last.
- **De-emphasise to emphasise.** Make supporting text quieter (muted colour, smaller) instead of making the headline louder.
- **Squint test:** blur the screenshot (or view at 25%). The focal point and the primary action must still be obvious; the reading path must be Z (sparse) or F (dense) without dead ends.
- Labels are secondary to values ("$49" matters more than "Price"). Data, names and outcomes come first; their labels come after.
- Size contrast between levels must be **decisive**: ≥ 1.25× between adjacent text levels, ≥ 2× between display and body. Small differences read as mistakes.
- **Von Restorff:** the thing that differs is the thing that's remembered. Spend difference on the primary action and the key claim only.

## 2. Typography

**Choice**
- One or two families at most: a display face with character + a highly legible text face, or a single versatile family with a wide weight range. A third only for code or data (monospace).
- Pair by **contrast in one dimension** (serif/sans, geometric/humanist), harmony in the others (similar x-height, similar mood).
- Avoid the defaults that signal "template": Inter-for-everything with no display contrast; system fonts with no tuning.

**Scale**
- Use a modular scale. Ratio **1.2–1.25** for dense UI and docs, **1.25–1.333** for marketing pages, **1.414–1.618** for editorial/expressive heroes.
- Body: **16–18 px** (marketing 17–20 px). Never below 14 px for anything a user must read; 12 px only for legal/meta.
- Use fluid sizes (`clamp()`) for display text: e.g. `clamp(2.5rem, 1.6rem + 4vw, 5.5rem)`.

**Measure, leading, tracking**
- Line length **45–75 characters**, ideal ~66 (`max-width: 65ch` for body).
- Line height: body **1.45–1.65**; headings **1.05–1.2**; display ≥ 64 px **0.95–1.1**. Leading shrinks as size grows.
- Tracking: display sizes **−0.01 to −0.04 em**; body 0; ALL-CAPS and small labels **+0.04 to +0.12 em**.
- Never set long text in all caps, centred, or justified without hyphenation. Centre at most 3 lines.
- Avoid widows/orphans in headlines (`text-wrap: balance` for headings, `pretty` for paragraphs).
- Numbers in tables/prices: tabular figures (`font-variant-numeric: tabular-nums`).
- Weights: use 2–3 weights per family (e.g. 400/500/700). Hierarchy by weight needs ≥ 200 units of difference to be felt.

## 3. Space, grid and rhythm

- **One spacing scale, 4 px base** (4, 8, 12, 16, 24, 32, 48, 64, 96, 128, 160). Every margin, padding and gap comes from it.
- **Proximity carries meaning:** space *within* a group < space *between* groups, by at least 2×. Label-to-field 4–8; between items 16–24; between groups 32–48; between sections 96–160 (desktop), 64–96 (mobile).
- Start with too much whitespace and remove it. Cramped looks cheap; generous looks confident.
- **Grid:** 12 columns desktop (gutters 24–32), 8 tablet, 4 mobile (gutters 16). Content container 1120–1280 px; text columns narrower than the container.
- **Align to as few axes as possible.** Every new left edge costs clarity. Optical alignment beats mathematical (hang punctuation, nudge icons, centre play-triangles by their visual mass).
- **Rhythm across a page:** vary section density and layout (wide → narrow → full-bleed → split) so the page breathes, but keep the spacing *scale* constant. Monotony = every section the same width, padding and 3-card grid.
- Asymmetry is allowed when it is **balanced** (visual weight on both sides). Symmetry is calm; asymmetry is energetic: choose deliberately.

## 4. Colour

- Build **roles**, not swatches: `bg`, `surface`, `surface-raised`, `text`, `text-muted`, `border`, `accent`, `accent-contrast`, `success/warning/danger`, `focus`.
- **60 / 30 / 10:** dominant neutral, secondary neutral/brand, accent. The accent is scarce on purpose: it marks what's actionable or important.
- Neutrals carry a hint of the brand hue (tinted greys), never pure grey `#808080` next to a coloured brand.
- Avoid pure `#000` on pure `#fff` for large text areas; near-black (e.g. `#0B0B0F`) on off-white reduces glare. Pure black is fine for display type and dark themes.
- Make palettes in a perceptual space (OKLCH): steps evenly spaced in lightness, chroma reduced at the extremes.
- **Contrast is non-negotiable:** body text ≥ 4.5:1, large text (≥ 24 px, or ≥ 18.66 px bold) ≥ 3:1, UI components and focus indicators ≥ 3:1 against adjacent colours.
- Never use colour as the only signal (add icon, text or pattern).
- Dark mode is a separate design, not an inversion: raise surfaces with lighter tones instead of shadows, desaturate accents, avoid pure white body text (use ~90% white).
- Gradients: subtle, purposeful, brand-derived. A gradient is decoration: it competes with content.

## 5. Layout and composition (Gestalt)

- **Proximity, similarity, continuity, closure, common region, figure/ground**: use them to group without adding boxes. Every border or card you can replace with space is a win.
- Cards are for **independent, actionable** items. Don't card-ify everything.
- **Fitts:** primary targets large and close to where attention already is. **Hick:** fewer choices per decision. **Miller/chunking:** group long lists into 3–7 chunks.
- **Serial position:** the first and last items are remembered: open with the strongest claim, close with the strongest CTA.
- **Jakob's law:** people expect patterns from other sites (logo top-left links home, nav top, footer links bottom). Innovate in expression, not in conventions.
- Bento grids: vary tile sizes by importance; 1 hero tile, then supporting tiles; consistent gaps; each tile one idea.
- Full-bleed moments (media, colour bands) punctuate the page: ≤ 1 per 3 sections.

## 6. Imagery and iconography

- **Every image has a job:** show the product, prove a claim, set a mood, or humanise. Decoration-only images are the first to cut.
- **Art direction is consistent across a page:** same lighting, colour grade, crop style, perspective, and treatment (all photography, or all illustration, or all 3D, with deliberate exceptions).
- Product screenshots: real UI, crisp (2× density), cropped to the part that proves the claim, not the whole app at thumbnail size.
- Pick from a small set of aspect ratios per site (e.g. 16:9, 4:3, 1:1, 4:5) so the page feels systematic.
- Focal point stays visible at every breakpoint (art-directed crops or `object-position`).
- Text over images needs a guaranteed contrast (scrim, gradient overlay, or a solid panel); measure it, don't eyeball it.
- Icons: one family, one stroke weight, one corner style, optically sized to the text they accompany. No emoji as UI icons.
- Logos in logo clouds: monochrome, normalised by **visual weight** (not by width), aligned on a shared baseline.
- Never ship stock clichés (handshakes, people pointing at screens, generic "team laughing at laptop").

## 7. Motion and interaction

- Motion must **explain** (where something came from, what changed, what is related) or **give feedback**. Motion for its own sake is noise.
- Durations: micro-feedback (hover, press) **100–150 ms**; UI transitions (menus, accordions, tabs) **200–300 ms**; entrances **300–600 ms**; large page-level choreography ≤ **800 ms** total.
- Easing: entering = **ease-out** (decelerate, e.g. `cubic-bezier(0.16, 1, 0.3, 1)`); exiting = **ease-in**; moving on screen = ease-in-out. Avoid linear except for continuous loops (marquees, spinners).
- Stagger related items by **40–80 ms**; never make a user wait for choreography to finish before they can act.
- Animate only `transform` and `opacity` (and `clip-path`/`filter` sparingly) for 60 fps.
- Scroll-linked effects: subtle (parallax ≤ 10–20% offset), never hijack scroll speed, never hide content until an animation runs (content must be visible without JS).
- **`prefers-reduced-motion`:** replace movement with opacity or nothing; stop autoplay, parallax and marquees.
- Every interactive element has distinct **hover, focus-visible, active, disabled** states. Hover is never the only way to reveal content or actions (touch has no hover).
- **Doherty threshold:** respond to input within ~100 ms (optimistic UI, instant feedback).
- Affordance: links look like links, buttons look like buttons; clickable cards have one clear target, not nested competing ones.

## 8. Accessibility (WCAG 2.2 AA is the floor, not the goal)

- Semantic HTML first: landmarks (`header`, `nav`, `main`, `footer`), one `h1`, headings in order, lists as lists, buttons for actions, links for navigation.
- Everything operable by keyboard in a logical order; **visible focus** with ≥ 2 px outline and 3:1 contrast; focus never hidden behind sticky headers (2.4.11).
- Target size ≥ **24×24 px** (2.5.8); aim for 44×44 on touch.
- Text alternatives: meaningful `alt`, empty `alt=""` for decorative images, captions/transcripts for video, `aria-hidden` for decorative SVG.
- Don't trap focus outside modals; trap it inside modals and return it on close.
- Carousels/marquees: pause control, no auto-advance faster than 5 s, keyboard-operable, announce slide changes politely.
- Forms: visible labels (not placeholder-only), error messages tied to fields, no colour-only errors.
- Content reflows at 320 px width and 400% zoom without horizontal scroll.
- Respect user settings: reduced motion, increased contrast (`prefers-contrast`), dark/light preference, text resizing.

## 9. Content and copy

- **Specific beats clever.** "Ship invoices in 30 seconds" beats "Unlock the power of finance".
- Headline = the outcome; subhead = how/for whom; CTA = the verb + the object ("Start free trial", not "Submit").
- One idea per section, one sentence per idea in hero copy. Scannable: front-load keywords, short paragraphs (≤ 3 lines on desktop).
- Social proof is specific: named people, roles, companies, numbers. Never fabricated.
- Copy length is a design input: section choice must fit the real copy, never the other way around (no lorem ipsum in final output).

## 10. Conversion and page narrative

- Classic arc: **Hook → Problem/Desire → Solution → Proof → How it works → Objections (pricing/FAQ) → Action**. Adapt per category (see `.claude/skills/design-research/references/page-narratives.md`).
- Primary CTA visible above the fold, repeated at natural decision points (after proof, after pricing, at the end); same label each time.
- Reduce friction near CTAs: answer the top objection right beside them ("No credit card", "Cancel anytime").
- Trust signals early (logos, ratings) and close to the asks.

## 11. Responsive design

- Design mobile and desktop as **first-class compositions**, not one squeezed into the other. Re-order, re-crop and re-scale; don't just stack.
- Breakpoints follow content, defaults 390 / 768 / 1024 / 1440. Test 320 and 1920+ too.
- Touch: no hover-dependent features, thumb-reachable primary actions, 16 px minimum input text (prevents iOS zoom).
- Use container queries for components that live in different-width contexts.

## 12. Performance is design

- LCP ≤ 2.5 s, CLS ≤ 0.1, INP ≤ 200 ms on mid-range mobile.
- Images: AVIF/WebP, responsive `srcset`/`sizes`, explicit dimensions, lazy below the fold, `fetchpriority="high"` on the LCP image only.
- Fonts: ≤ 2 families, subset, `font-display: swap`, preload the 1–2 critical files, metric-matched fallbacks to avoid layout shift.
- JS animation libraries only where CSS can't do it.

## 13. Distinctiveness (avoid the "template look")

Red flags that make a site look generated or generic. Any build with 3 or more of these fails review:
- Purple/blue gradient blobs and glows as the main visual idea
- Gradient text on every heading
- Glassmorphism by default
- Every section centred, same padding, same width
- The "icon on top, title, two lines" 3-card feature row, repeated
- Emoji used as icons
- Vague superlative copy ("revolutionary", "seamless", "unlock", "supercharge")
- Fake or placeholder logos and testimonials
- Hero with a floating 3D blob and no product
- More than 2 button styles fighting for attention
- Motion on everything, all with the same fade-up

Distinctiveness comes from: one bold, ownable idea per site (a typographic voice, a signature layout move, a colour, a motion signature), real product imagery, and specific copy, executed with restraint everywhere else.

## 14. Rams test (final review)

Is it **useful, understandable, unobtrusive, honest, thorough down to the last detail, and as little design as possible**? If a detail serves none of these, remove it.
