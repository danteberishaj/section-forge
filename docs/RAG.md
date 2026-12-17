# Section Library (RAG)

The library has two jobs:

1. **Cache**: never re-crawl, re-capture or re-score a section that is already known.
2. **Memory**: remember what each build used, so the next build is different.

Code: [`src/section_forge/library`](../src/section_forge/library). MCP server: `section-library` in [`.mcp.json`](../.mcp.json) (`uv run sf library serve`).

## Storage

Everything lives under the data directory (`SF_DATA`, default `./data`, gitignored):

- `library.db` (SQLite): sources, sections, vectors (float32 BLOBs), projects, usage, fingerprints. Schema: [`schema.sql`](../src/section_forge/library/schema.sql).
- `sections/<id>/shallow.png`: the screenshot the visual vector is computed from.
- Deep captures stay in their `data/captures/<id>/` folders; the section row points at them.

Search is brute-force numpy over the vectors. That is fast enough for tens of thousands of sections and keeps the library a single file with no extra service.

### Entities

| Entity | Key fields |
|---|---|
| `source_site` | preview URL, template slug, name, creator, category, price, `lists` (`{"best": 3, "trending": 12}`: list → rank) |
| `section` | source, page URL + selector, position, archetype (+ how it was guessed; `manual` wins), outline, tags (`auto` + `agent`), depth `shallow → captured → verified`, screenshot, capture/spec paths, rubric score + notes, content hash |
| `section_vector` | `visual`, `structure`, `content`, `expressive` per section (schema v2) |
| `project` | id, name, category, brief hash |
| `usage` | project, section, page, slot, variation operators |
| `site_fingerprint` | archetype sequence per page, section and source ids, operators, token profile, layout vector |

### Vectors (local and deterministic: no model download, no API key)

| Kind | From | Features |
|---|---|---|
| `visual` (82) | screenshot | 4×4 grid of mean YCbCr, 4×4 grid of edge density (at 256 px), luminance mean/contrast, value-weighted saturation, colourfulness, warm/cool balance, aspect, saturation-weighted hue histogram |
| `structure` (14) | outline | log counts of headings, images, videos, SVGs, buttons, links, inputs, lists, words; aspect; h1, price, quote, details flags |
| `content` (9) | outline | the shape a section holds: headings, items (h3+ or lists), words, images, videos, buttons, inputs, price, quote |

Similarities are bounded 0–1 and explainable: weighted mean absolute differences per feature group, not cosine on opaque embeddings.

### Mood tags

Computed on ingest and searchable via `mood`:
- **tone:** `dark` / `mid-tone` / `light`
- **colour:** `muted` / `balanced-colour` / `vivid`
- **temperature:** `warm` / `neutral-temp` / `cool`
- **density:** `airy` / `medium-density` / `dense` (calibrated on real Framer templates: minimal ≈ 0.01–0.06 edge density, card grids ≈ 0.2–0.3)
- **media:** `image-led` / `mixed-media` / `text-led` / `video`
- **after a deep capture:** `motion:none|subtle|rich`, `motion:scroll-linked`, `motion:loop`, `display-type`

The agent adds its own (e.g. `editorial`, `brutalist`, `playful`) with `rate_section`. Those are stored as `agent` tags and survive re-ingests.

Hosted multimodal embeddings (for "find me something that feels like X" from text) remain an optional later addition. The rules and tools don't depend on them.

## Retrieval scoring

For a slot `s` in a project `p`, each candidate section `c` gets:

```
score(c) = 0.35 · content_fit(s.content_shape, c.content)    # 0.5 when no shape is given
         + 0.20 · mood_match(s.mood, c.tags)                  # share of requested tags present
         + 0.25 · quality(c)                                  # rubric score / 100, else prior from marketplace rank
         − 0.30 · usage_penalty(c)                            # Σ 0.5^(age_days / 30) over past uses, capped at 1
         − 0.20 · source_penalty(c.source)                    # 0.5 if the source was used in the last 5 projects + share in this plan
         − 0.35 · max sim(c, already_selected)                # MMR (0.6 visual + 0.4 structure): keeps the page varied
         + w_b · expressive(c)                                # boldness: safe 0, bold 0.30, wild 0.50 (library/expressive.py)
```

The quality prior is 0.55, plus up to 0.15 for the Best list and up to 0.08 for Trending (decaying with rank), plus 0.05 if verified. Every result carries its `components`, so the agent can explain a pick.

Hard filters before scoring:
- Section used in any of the last **K = 5** projects → excluded. Older uses only add the decaying usage penalty.
- A source site that would exceed **40 %** of the plan (`(already from that source + 1) / max(plan_size, selected + 1)`) → excluded.
- Sections already in `selected` → excluded.
- `gap: true` when fewer than **6** candidates remain → research crawls for that slot.

## Novelty check (site level)

`check_novelty(plan)` builds the plan's fingerprint and compares it with every recorded build (optionally only the same category):

| Component | Distance | Weight |
|---|---|---|
| Archetype sequence | normalised edit distance per page | 0.30 |
| Layout | 1 − visual similarity of the mean visual vectors | 0.25 |
| Sections | 1 − overlap (a shared section with different operators counts half) | 0.20 |
| Sources | 1 − Jaccard of source sites | 0.10 |
| Token profile | mean normalised difference of type ratio, spacing base, radius, colour temperature, contrast, motion, dark (only when both plans have one) | 0.15 |

`novelty = min over past builds of the combined distance`; `ok` requires `novelty ≥ τ` (0.35) **and** no plan-rule problems:
- at least 3 sources per page;
- no source above 40 %;
- nothing used in the last 5 projects;
- no duplicates.

`suggest_swap` names the plan section most similar to the nearest past site. Research swaps it and retries (max 5 rounds), then reports to the user.

## Variation operators

These are applied in the build step to a spec and recorded in `usage`, so they also count toward novelty:
`mirror` · `re-grid` (e.g. 3-col → bento) · `media-swap` (image ↔ video ↔ 3D/illustration) · `density` (compact ↔ airy) · `motion-swap` (fade-up ↔ clip-reveal ↔ none) · `surface` (flat ↔ card ↔ glass).

## Freshness & coverage

- `coverage_report` gives, per archetype: eligible (not used in the last 5 projects), fresh (< 90 days), verified, and distinct sources. An archetype is a **gap** when it has fewer than N fresh candidates or fewer than 3 sources.
- Search results carry `stale: true` for sections older than 90 days. Re-check those (source still up? `content_hash` changed?) before reverse-engineering.
- Re-segmenting a page replaces its old shallow sections that were never used or rated.
- A re-ingest never downgrades depth (`verified` stays verified) and never overwrites a `manual` archetype or the agent's tags and score.
- Crawl budget per run is capped (default 5 templates) to stay polite and fast.

## MCP tools (`section-library`)

| Tool | Purpose |
|---|---|
| `search_sections(slot, content_shape?, mood?, project_id?, selected?, plan_size=7, category?, k=20, include_excluded=false)` | Scored, filtered candidates with score components; `slot` can be `"features\|services"` |
| `get_spec(section_id)` | Row, source, tags, outline, quality, files, usage history, spec or compact deep-capture summary |
| `upsert_section(crawl_run_dir? \| capture_dir? [archetype] \| section_id + verify_report [+ spec_path])` | Add a crawl run, upgrade to `captured`, or mark `verified` |
| `rate_section(section_id, score?, notes?, tags?, archetype?)` | Cache the rubric result |
| `check_novelty(plan, project_id?, tau=0.35, category?)` | Fingerprint distance to past builds + plan rule problems + swap suggestion |
| `record_usage(project_id, plan, name?, category?, brief_hash?)` | After a build: usage + fingerprint (re-recording replaces) |
| `coverage_report(category?, project_id?, min_candidates=6)` | Gaps to crawl |

The same operations are available as `uv run sf library ingest | search | coverage | show | rate | serve`.
