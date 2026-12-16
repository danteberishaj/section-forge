# Section Forge

Agent that builds frontend web apps from a content brief. Read docs/PLAN.md first.

- The design standard is docs/design-principles.md. Every choice (picking, describing, building, reviewing) is judged against it.
- Every build runs, in order: design-research skill → section-reverse-engineer skill → image-audit (pre-build) → build → design review → QA gate (incl. image-audit rendered mode) → record usage. Never skip the first three.
- The Section Library (packages/library, MCP) is queried before any crawl. Crawls fill gaps only.
- Never ship source copy, images, logos, icons, video or licensed font files; always recombine sections from ≥3 sources and re-skin with the user's brand.
- Never ship placeholder images or lorem ipsum. Never generate images without the user's approval.
- Specs, plans and manifests must validate against schemas/.
- Generated sites go in projects/<name>/ (gitignored).
- Image checks: `node packages/image-audit/audit.mjs` (files) and `packages/image-audit/rendered-audit.js` (built pages).
