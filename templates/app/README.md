# Next.js app template

The base scaffold that `sf build init` copies into `projects/<name>/app`:

- **Framework:** Next.js 16 (App Router) + TypeScript 5.9, static export (`output: "export"`, served from `out/`).
- **Styling:** Tailwind CSS 4.
  - `src/styles/tokens.css` is written by `sf build tokens`: colour roles only, the type scale, radius and motion.
  - The scan covers `src/` only.
- **Fonts:** `src/app/fonts.ts` is written by `sf build tokens`. It loads open families through `next/font` (self-hosted at build time).
- **Motion:** CSS first (design-principles §7; scroll timelines cost ~0 ms of blocking time). The `motion` package stays in the stack for what CSS can't do (drag, layout and shared-element animations); import it only in the component that needs it, behind `useReducedMotion`, so it is bundled only there.
  - `Reveal` (server component) rises into place on a view timeline; `delay` staggers with `--i`. `FillIn` pops `[data-fill]` children in turn.
  - Scroll utilities: `sv-rise`, `sv-slide`, `sv-pop`, `sv-draw`, `sv-swing`, `sv-tilt`, `sv-parallax` (on an `overflow: clip` frame), `spin-scroll`.
  - Load classes for a few non-LCP elements in the first viewport: `hero-letter`, `pin-in`, `pop-in`, `rise-in`; on interaction: `unzoom-in`, `slide-in`, a tossed deck (`data-dir` / `data-pos`), `marquee-track`, `smooth-details`; the CSS-only `settle`.
  - Everything is transform-only and sits inside `prefers-reduced-motion: no-preference`; the global reduced-motion rule turns the rest off.
- **UI primitives:** `Button` (primary / outline / inverse / link, ≥ 44 px targets) and `Container`.
  The layout adds a skip link and `:focus-visible` rings in the `focus` role.
- **Content:** `src/content/site.json` holds the brief's own words, written by `sf build init`.
- **Toolchain:** `lighthouse` is a dev dependency so the QA gate runs it locally.

Status: done (M5). Sections are project-specific and live in the project's `src/components/sections/`.
