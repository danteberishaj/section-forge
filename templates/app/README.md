# Next.js app template

The base scaffold that `sf build init` copies into `projects/<name>/app`:

- **Framework:** Next.js 16 (App Router) + TypeScript 5.9, static export (`output: "export"`, served from `out/`).
- **Styling:** Tailwind CSS 4.
  - `src/styles/tokens.css` is written by `sf build tokens`: colour roles only, the type scale, radius and motion.
  - The scan covers `src/` only.
- **Fonts:** `src/app/fonts.ts` is written by `sf build tokens`. It loads open families through `next/font` (self-hosted at build time).
- **Motion:** `<MotionConfig reducedMotion="user">`, plus two client helpers:
  - `Reveal` fades and rises on entry. It is armed only below the fold after hydration, so content is visible without JS.
  - `FillIn` staggers `[data-fill]` children.
  - The `settle` utility is a CSS-only entrance.
  - The global reduced-motion rule turns everything off.
- **UI primitives:** `Button` (primary / outline / inverse / link, ≥ 44 px targets) and `Container`.
  The layout adds a skip link and `:focus-visible` rings in the `focus` role.
- **Content:** `src/content/site.json` holds the brief's own words, written by `sf build init`.
- **Toolchain:** `lighthouse` is a dev dependency so the QA gate runs it locally.

Status: done (M5). Sections are project-specific and live in the project's `src/components/sections/`.
