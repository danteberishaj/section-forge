# Builder (`sf build`)

Turns an approved plan into a running site and proves it with the QA gate. The deterministic parts are code here; writing
each section component is the site-builder agent's job, done from the build briefs this module writes.

```
sf build init    projects/<name>        # templates/app → app/, site.json from the brief, tokens, npm install
sf build tokens  projects/<name> [--radius 16 --display-max 64 …]   # design-system synthesis (overrides are kept)
sf build briefs  projects/<name>        # build/briefs/NN-slot.md: plan decisions + measured spec, per section
  … the agent writes app/src/components/sections/*.tsx from the briefs (real brief copy only) …
sf build site    projects/<name>        # next build → app/out (static export)
sf build review  projects/<name>        # screenshots 1440/768/390 + measured checks → build/review/review.md
sf build qa      projects/<name>        # the QA gate → build/qa/report.{json,md}; exit 1 on any failure
sf build record  projects/<name>        # after a pass: record_usage (sections, operators, token profile) + palette
```

## Design-system synthesis (`tokens.py`)

- **Colours:** the approved palette's roles, unchanged. Tailwind's default palette is cleared, so only roles exist as utilities.
- **Container and gutter:** median source content width (clamped to 1120–1280) and median mobile inset.
- **Radius:** median source card radius on the scale. Buttons are pills only if most sources use pills.
- **Motion:** median measured hover timing, clamped to §7's 100–150 ms.
- **Type:** ratio from density (§2), body 18 px, display clamped to the hero source's largest size.
  Families are open (Geist, Source Sans 3, …) and served by `next/font`.
- **Section padding:** half the §3 section gap per side.

Every decision is written with its reason to `plan/design-system.json` (`why`), alongside the `token_profile` that `record` stores.

## QA gate (`qa.py`)

The gate serves `app/out` locally, gzipped with immutable caching as a static host would. Thresholds are the standard's;
never loosen them to pass.

| check | passes when |
|---|---|
| `axe@1440`, `axe@390` | 0 serious/critical violations after scrolling the page (entrances done) |
| `keyboard.path` | skip link first; every Tab stop reached once, in DOM order (`tabindex=-1` elements, such as the inactive tabs of a roving-tabindex tab list, are not Tab stops); ring ≥ 2 px; never covered (hit-test at the centre) or off-screen; targets ≥ 24 × 24 |
| `keyboard.menu` | mobile menu opens from the keyboard, traps focus, closes on Esc, returns focus |
| `keyboard.widgets` | accordion and toggles operate from the keyboard |
| `overflow.320-1920` | no horizontal scroll at 9 widths (320 px also covers 400% zoom) |
| `reduced-motion` | no running animation and no dimmed text after scrolling, under `prefers-reduced-motion` |
| `content-without-js` | no text hidden with JS off (§7: content never waits for an animation) |
| `structure`, `anchors` | one h1, no heading skips, landmarks, `lang`, title, description; every `#anchor` exists |
| `no-placeholder-copy` | no lorem / placeholder / TODO |
| `no-unapproved-media` | every image, video and background (each srcset candidate counted) comes from the brief's assets or the pre-build export (`plan/image-manifest.export.json`) |
| `no-source-copy` | no 6-word run shared with the planned sections' captured text |
| `image-audit.rendered` | 0 fails at 390 and 1440 (`sf image-audit rendered`) |
| `lighthouse.mobile`, `.desktop` | perf ≥ 90, a11y ≥ 95, best practices ≥ 95, LCP ≤ 2.5 s, CLS ≤ 0.1 (Playwright's Chromium) |

## Paceline (first end-to-end build)

14 sections from 7 sources, product UI built in HTML, names as text, no images. The gate passed on the third run:

- axe: 0 violations at both widths.
- Lighthouse 100 / 100 / 100 / 100 on mobile and desktop; LCP 0.9 s mobile; CLS 0.

Review findings and the content gaps left for the user (signup URL, contact, legal pages) are in `projects/paceline/build/review/review.md`.

## Whiskerwood (second build: photos)

A neighbourhood pet shop with grooming: 11 sections from 6 sources (novelty 0.71) and a Color Swirl palette (pine, cream, mustard, sage). Ten generated photographs went through the full image path: the user approved each one (one was regenerated); `sf image-audit export` then produced 74 files within budget. The site shows them with `<picture>` (AVIF source, WebP `<img>`) from `images.json`, because a static export can't produce optimised srcsets with `next/image`. The gate passed with all 16 checks:

- axe: 0 at both widths. Lighthouse: 99 / 100 / 100 / 100 mobile (LCP 2.2 s) and 100 across the board on desktop (LCP 0.5 s); CLS 0.
- The first photo build exposed three measurement bugs, all fixed with tests and with no threshold changed. Resolution read the density-corrected `naturalWidth` of srcset images. The media check didn't know the export manifest. The keyboard walk counted roving-tabindex tabs as Tab stops.

Review and content gaps (booking URL, logo, privacy page, copy approval): `projects/whiskerwood/build/review/review.md`.

## Whiskerwood B (variant: same brief and photos, bolder sections)

Same brief and the same ten approved photos, a new direction (characterful, lively, crafted; signature: tilted snapshot prints) and 11 different sections from 8 sources (novelty 0.78): a giant-word hero (sorbet) with a pausable marquee, a horizontal department accordion (kringle) on native exclusive `<details name>`, an editorial grooming collage (mod-rane), a staircase of steps (feminist), a manifesto with inline photo pills (auvr-n), a tilted testimonial deck (kringle), a price menu board (moka-cafe), a ruled FAQ (wildstay) and a visit card with a breakout snapshot (hotpress). Palette: Design Seeds' Mineral (apricot, aubergine, terracotta, brick band). Type: the new `contrast-serif` personality (Playfair Display) with Manrope. 14 photo slots from the 10 files (crops checked; 78 exports). Gate: all 16 checks; Lighthouse mobile 90–94 across runs (total blocking time flagged), desktop 100.

- One spec (sorbet's footer) failed verify on a frame-edge artefact: its bottom edge moved 1 device px out of the frame. Fixed in `capture/diff.py` with tests (and a negative control); no threshold changed.
- Hero scroll drift is a CSS scroll timeline, not script: Motion's `useScroll` cost measurable blocking time on a throttled phone.
