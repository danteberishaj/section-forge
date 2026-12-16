# Accessibility Checklist (WCAG 2.2 AA)

Run for every section. Each failure becomes an `issues[]` + `fixes[]` pair in the spec. Criterion numbers are WCAG 2.2.

## Every section
| Check | WCAG | How |
|---|---|---|
| Correct landmark / sectioning (`section` with accessible name, `header`, `nav`, `footer`) | 1.3.1 | a11y snapshot |
| Heading levels in order, no skips; section has a heading (visually hidden if needed) | 1.3.1, 2.4.6 | a11y snapshot |
| Text contrast ≥ 4.5:1 (≥ 3:1 for ≥ 24 px or ≥ 18.66 px bold) | 1.4.3 | computed colours, incl. text over images/gradients at worst point |
| Non-text contrast ≥ 3:1 (borders of inputs, icons that carry meaning, focus rings) | 1.4.11 | computed colours |
| Information not conveyed by colour alone | 1.4.1 | visual review |
| Reflow at 320 px, no 2-D scrolling | 1.4.10 | stress-small capture |
| Text spacing override doesn't break layout (line-height 1.5, letter 0.12em, word 0.16em, paragraph 2em) | 1.4.12 | inject CSS and re-screenshot |
| All interactive elements reachable and operable by keyboard, logical order | 2.1.1, 2.4.3 | Tab walk |
| Visible focus indicator | 2.4.7 | focus screenshot per element |
| Focus not obscured by sticky elements | 2.4.11 | Tab walk with sticky header |
| Target size ≥ 24×24 or enough spacing | 2.5.8 | boxes |
| Link/button names meaningful out of context ("Read more about pricing", not "Read more") | 2.4.4, 4.1.2 | a11y snapshot |
| Images: meaningful `alt`; decorative `alt=""`; text in images avoided | 1.1.1, 1.4.5 | DOM + image-audit |
| Motion: pause/stop for anything moving > 5 s; reduced-motion respected | 2.2.2, 2.3.3 | animation dump |
| No flashing > 3 per second | 2.3.1 | animation dump |
| Language of parts if mixed languages | 3.1.2 | DOM |

## By section type
- **Hero:** only one `h1` on the page (usually here); background video has a pause control; text over media has guaranteed contrast at every breakpoint.
- **Navigation:** skip link first; current page `aria-current="page"`; mobile menu button labelled, `aria-expanded`; Esc closes.
- **Logo cloud:** logos have company names as `alt` (or one group label + `alt=""` if purely decorative); marquee pausable.
- **Features / bento:** cards with links use one link per card; icons decorative (`aria-hidden`) unless they carry meaning.
- **Tabs / carousels / accordions:** keyboard model and ARIA per `interaction-catalog.md`.
- **Testimonials:** quotes in `<blockquote>` + `<figcaption>`/cite; avatar `alt=""` when the name is adjacent; star ratings have a text equivalent ("4.8 out of 5").
- **Stats:** numbers with context in the same accessible text ("12,000 teams", not a lone "12k"); count-up animation doesn't block reading and is off under reduced motion.
- **Pricing:** plans in a list; the recommended plan marked in text, not just colour; feature ticks/crosses have text equivalents; toggle announced.
- **FAQ:** buttons for questions; answers associated; headings for questions if the FAQ is long.
- **Forms / newsletter:** visible label; errors linked via `aria-describedby`; autocomplete attributes; no placeholder-only labels; success announced.
- **Footer:** `nav` with label for link groups; social icons labelled; copyright not tiny-contrast.

## Spec output
```json
"accessibility": {
  "issues": [{ "rule": "1.4.3", "element": "hero.subhead", "description": "3.1:1 on photo at 390 px" }],
  "fixes":  [{ "issue": "1.4.3 hero.subhead", "fix": "Add 0→60% black gradient scrim under text block; measured 7.2:1" }]
}
```
