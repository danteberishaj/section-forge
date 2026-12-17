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

- Motion must **explain** (where something came from, what changed, what is related), **give feedback**, or **carry the concept** (§15: a motion signature borrowed from the concept's world, such as signs that swing, tickets that flip, cards that are tossed). Motion that does none of these is noise.
- How much motion is set by the brief's boldness (§15): *safe* = entrances and states; *bold* = scroll moments on the set pieces and physical states (lift, tilt, settle); *wild* = a scroll moment in most sections and one signature motion repeated through the page.
- Durations: micro-feedback (hover, press) **100–150 ms**; UI transitions (menus, accordions, tabs) **200–300 ms**; entrances **300–600 ms**; large page-level choreography ≤ **800 ms** total.
- Easing: entering = **ease-out** (decelerate, e.g. `cubic-bezier(0.16, 1, 0.3, 1)`); exiting = **ease-in**; moving on screen = ease-in-out. Avoid linear except for continuous loops (marquees, spinners).
- Stagger related items by **40–80 ms**; never make a user wait for choreography to finish before they can act.
- Animate only `transform` and `opacity` (and `clip-path`/`filter` sparingly) for 60 fps. **Never animate the opacity of text**: content must be readable at every frame, with JS off and under reduced motion.
- Prefer **CSS scroll-driven animations** (`animation-timeline: view()` / `scroll()`) over JS: measured at ~0 ms of blocking time against ~120 ms for time-based load animations. They are transform-only, run without hydration, and degrade to static in browsers without them. The template's `sv-*` utilities and `Reveal` are built this way.
- **Never animate the LCP image during load.** A scaled or rotated element is measured by its first-paint box, so a "settling" photo can become the LCP element; animate the secondary images, not the hero image.
- Scroll-linked effects: transform-only, offsets ≤ 20 %, never hijack scroll speed, never hide content until an animation runs. A view() timeline reads the nearest scroll container: use `overflow: clip`, not `hidden`, on ancestors.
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
- Drop shadows, bevels or outlines on display type (kitsch signage; see `docs/design-verdicts.md`)
- One display face in capitals doing every job: fascia, every heading, prices, stats, footer
- The same boxed badge or label device opening every section
- A saturated yellow or mustard accent on a yellow-cream ground: the whole page turns yellow
- Broken details visible in a screenshot: text overflowing its box, text colliding with text, clipped labels
- "AI slop" tells: tilted polaroids, round stickers, cream paper with a serif, cosy collage as the main idea,
  decoration that isn't about the content, every section built the same way
- Dull colour: a muddy, low-energy palette at one weight everywhere, with no colour moment
- Template-era sections (heading-left rows, card rows) re-skinned, with no modern composition anywhere
- Motion that only fades or rises things into place: correct, smooth and inert

Note "Motion on everything, all with the same fade-up": the problem is sameness, not quantity. Varied motion that carries one concept (§15) is a strength.

**Design verdicts.** `docs/design-verdicts.md` lists every build the user judged (good, fine or rejected), with
screenshots and the rules each verdict became. Read it before choosing the concept, type, colour and layouts; a design
that repeats one of its failures fails review whatever the scorecard says, and a "good" build is the level to reach
with a different concept, never a template to copy.

Distinctiveness comes from: one bold, ownable concept per site (§15), carried **consistently** through type, layout, colour, imagery and motion; real product imagery; and specific copy. Consistency is the discipline, not timidity: a concept applied in two places and abandoned everywhere else reads as a template with a gimmick.

## 14. Rams test (final review)

Is it **useful, understandable, unobtrusive, honest, thorough down to the last detail, and as little design as possible**? If a detail serves none of these, remove it.

## 15. Boldness and the concept

A site people remember has **one idea borrowed from outside web design** and the nerve to carry it. The brief's `creative.boldness` sets how far each build pushes; **the floor never moves**: accessibility (§8), performance (§12), honest content (§9) and the QA gate are identical at every level.

**The concept.** Before searching sections, draft three contrasting concepts, each from a different world (a shop sign, a seed packet, a gig poster, a museum label, a menu board, a ticket, packaging, a broadsheet, an instrument panel, a scrapbook…) with a type voice, layout devices, colour behaviour, image treatment, motion signature and set pieces (`sf research concept`). Pick the **boldest one that fits** the brand and its audience, say why, and let the user veto it at plan approval. Never repeat the territory of a recent build. Prefer a world with time or sequence in it (a film, a broadcast, a journey, a performance), or say how the scroll tells this concept's story: the build the user rated good got its motion from its concept.

**Levels.**

| | safe | bold (default) | wild |
|---|---|---|---|
| Set pieces per page (sections people remember; the hero is one) | none required | ≥ 1 per 3 sections, at least 3, hero included | ≥ 1 per 2 sections, at least 4 |
| Runs of plain sections | — | at most 2 in a row | at most 1 |
| Creative moves per section | — | 2 (1 for a set piece) | 3 (2 for a set piece) |
| Display type | the scale | hero ≥ 6 vw, largest ≥ 5 × body | hero ≥ 9 vw, largest ≥ 7 × body |
| Hand-made moves on the page (tilt, overlap) | — | ≥ 3 | ≥ 6 |
| Colour fields | ≥ 1 band | ≥ 2 distinct section colours | ≥ 3 |
| Motion | entrances, states | scroll moments on set pieces (≥ 4) | a scroll moment in most sections (≥ 8) |
| Sameness | — | ≤ 2 equal card rows, ≤ 4 centred headings | ≤ 1 and ≤ 2 |
| Pinned story scenes (a stage that holds while scroll changes it) | — | ≥ 1, the signature moment | ≥ 2 |
| Accent as a field (a section ground or giant element) | — | ≥ 1 | ≥ 1 |
| Tilted elements (a slop tell in numbers) | — | ≤ 3 | ≤ 6 |

**Creative moves** (plan operators; how and the guardrail for each are in `research/creative.py`): oversize-type, break-grid, overlap, tilt, color-block, collage, sticker, marquee, deck, stagger-layout, scroll-moment. A move changes expression, never reading order or content.

**Structure is the skeleton.** A source section gives reading order, content capacity and the interaction pattern. Within those, the concept may change scale, overlap, rotation, colour fields and the grid. Recombining sources from ≥ 3 sites and re-skinning with the brand still applies.

**One crafted detail per section** at bold and wild: a hand-drawn underline, a stamp, a ticket edge, a number set as a shape, a small surprise on hover. Details are where a site stops looking generated.

**The award bar** (the user's standard; `docs/design-verdicts.md`). "Fine" is a failure. A build is ready to show
only when the review can answer: (1) what is the wow in the first viewport, (2) what is the signature moment someone
would screenshot or send to a friend, (3) which real award-winning site it stands next to, and why. Bold means bold
*and* refined: confident colour in big deliberate fields (never muddy, never garish), at least two sections in modern
compositions (pinned scroll story, horizontal run, full-bleed type and image interplay, masked reveals, bento or
editorial grids with real scale contrast, sticky stacks), and choreographed motion with at least one moment that
responds to the visitor. Fade-and-rise is the default to beat, never the goal.

**Review.** The design review measures these (hero display size, rotated and overlapping elements, colour fields, scroll moments, sameness, pinned scenes, accent fields) against the level and lists the gaps as warnings for the judgement, then shows the build's numbers next to every rated build's. Counts alone don't separate fine from good: the "fine" build outscored the "good" one on most of them. They are not gate checks: a calm brand can ask for `safe`, and a bold one can earn an exception with a reason.

