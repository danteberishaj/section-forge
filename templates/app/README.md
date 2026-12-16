# Next.js app template

Base scaffold the site-builder copies into `projects/<name>/app`:

- Next.js (App Router) + TypeScript, static export by default
- Tailwind CSS with design tokens as CSS variables (`src/styles/tokens.css`, filled by design-system synthesis)
- Motion for animation, every effect with a `prefers-reduced-motion` variant
- `next/image` for all images (explicit sizes, `priority` only on the LCP image), `next/font` for self-hosted licensed/open fonts
- ESLint (`jsx-a11y`), Playwright + axe and Lighthouse checks wired to `sf` QA commands

Status: not started (milestone M5).
