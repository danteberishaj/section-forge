# Section Forge

Agent that builds frontend web apps from a content brief. Read docs/PLAN.md first.

- Every build runs, in order: design-research skill → section-reverse-engineer skill → build → QA gate → record usage. Never skip the first two.
- The Section Library (packages/library, MCP) is queried before any crawl. Crawls fill gaps only.
- Never ship source copy, images, logos, icons or licensed font files; always recombine sections from ≥3 sources and re-skin with the user's brand.
- Specs and plans must validate against schemas/.
- Generated sites go in projects/<name>/ (gitignored).
