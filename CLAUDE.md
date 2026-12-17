# Section Forge

Agent (Python) that builds Next.js websites from a content brief. Read docs/PLAN.md first.

- The design standard is docs/design-principles.md. Every choice (picking, describing, building, reviewing) is judged against it.
- docs/design-verdicts.md records every build the user judged (good, fine, rejected), with screenshots and the rules they became; docs/design-verdicts.json feeds concept scoring and the design review. Read it before concept, type, colour and layout choices; never repeat a failure; a "fine" build is a failure to beat; a "good" build is the level to reach with a different concept, never a template. Record each new verdict there (entry, screenshot, JSON with the review scorecard).
- Every build runs, in order: design-research skill → color-palette skill → section-reverse-engineer skill → image-audit (pre-build) → build → design review → QA gate (incl. image-audit rendered mode) → record usage. Never skip the first four.
- The Section Library (src/section_forge/library, MCP) is queried before any crawl. Crawls fill gaps only.
- Never ship source copy, images, logos, icons, video or licensed font files; always recombine sections from ≥3 sources and re-skin with the user's brand.
- Never ship placeholder images or lorem ipsum. Never generate images without the user's approval.
- Specs, plans and manifests must validate against schemas/.
- Generated sites go in projects/<name>/ (gitignored).
- Colour research reads only sources whose robots.txt allows it (Design Seeds, the library, the user's own images). Pinterest, Dribbble, Behance, Coolors, Color Hunt and Reddit are never fetched: ask the user to save pins and pass them with `sf palette run --image`.
- Image checks: `uv run sf image-audit files …`, `uv run sf image-audit export <manifest> <out>` (pre-build) and `uv run sf image-audit rendered <url>`.
- Stack: the agent and its tools are Python (uv, `src/section_forge`); generated sites are Next.js (App Router, TypeScript, Tailwind, Motion, next/image, next/font).
- Run tests with `uv run pytest` (`-m "not browser"` skips the Chromium tests).
- Windows without long paths: keep `SF_DATA` (and the project) at a short path, or crawl screenshots fail to save past 260 characters.
- Design research: `uv run sf research run projects/<name>/brief.json`, then score, `--pick`, rewrite fit notes and `sf research render`.
- Section specs: `uv run sf spec run --plan projects/<name>/plan/section-plan.json` (capture → spec → grey-box verify → library). Never loosen the verify thresholds to make a section pass.
- Build: `uv run sf build init|tokens|briefs|site|review|qa|record projects/<name>` (see src/section_forge/build/README.md). Write components from `build/briefs/`; builder-written connective copy goes in `src/content/copy.ts` for approval. Never loosen the QA gate's thresholds.
