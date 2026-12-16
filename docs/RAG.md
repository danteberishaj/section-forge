# Section Library (RAG)

The library has two jobs:

1. **Cache**: never re-crawl or re-capture a section that is already known.
2. **Memory**: remember what each build used, so the next build is different.

## Storage

- `data/library.db` (SQLite): metadata, usage, fingerprints. Schema: [`src/section_forge/library/schema.sql`](../src/section_forge/library/schema.sql).
- `data/vectors/` (LanceDB): embeddings.
- `data/captures/<section_id>/`: screenshots per breakpoint, raw capture JSON, spec JSON.

### Entities

| Entity | Key fields |
|---|---|
| `source_site` | url, template name, creator, marketplace rank/badges, category, captured_at |
| `section` | source_site_id, archetype, order on page, capture depth (`shallow` / `verified`), spec path, quality score, tags (mood, density, media type, motion intensity) |
| `section_embedding` | `visual` (screenshot), `structure` (layout tree + archetype text), `content_shape` (slot types/counts/lengths) |
| `project` | brief hash, category, created_at |
| `usage` | project_id, section_id, page, slot, variation operators applied |
| `site_fingerprint` | project_id, archetype sequence, layout embedding, token profile vector |

## Retrieval scoring

For a slot `s` in a project `p`, each candidate section `c` gets:

```
score(c) = w_fit   · sim(content_shape(s), c.content_shape)
         + w_style · sim(brand_mood(p), c.visual)
         + w_q     · c.quality
         − w_use   · usage_penalty(c)          # uses, decayed by age (half-life 30 days)
         − w_src   · source_penalty(c.source)  # same source site used recently / already in this plan
         − w_mmr   · max sim(c, already_selected)   # MMR: keep the page varied
```

Hard filters before scoring:
- Section used in any of the last **K = 5** projects → excluded.
- Same source site already provides ≥ 40% of this plan → excluded.
- `capture depth = shallow` is allowed in research; reverse-engineering upgrades it to `verified`.

## Novelty check (site level)

After selection, compute the candidate **site fingerprint**:
- archetype sequence (e.g. `hero-split › logo-cloud › bento-4 › testimonial-carousel › pricing-3 › faq › cta-band`), compared with normalised edit distance
- layout embedding (mean of selected sections' structure embeddings)
- token profile (type scale ratio, spacing base, radius, color temperature/contrast, motion intensity)

`novelty = min over previous fingerprints of combined distance`. If `novelty < τ` (default 0.35), research swaps the section that contributes most to the similarity and retries (max 5 rounds), then reports to the user.

## Variation operators

Applied in the build step to a spec, recorded in `usage` so they also count toward novelty:
`mirror` · `re-grid` (e.g. 3-col → bento) · `media-swap` (image ↔ video ↔ 3D/illustration) · `density` (compact ↔ airy) · `motion-swap` (fade-up ↔ clip-reveal ↔ none) · `surface` (flat ↔ card ↔ glass).

## Freshness & coverage

- `coverage_report` lists archetypes × categories with < N verified, unused-recently candidates → research crawls only those gaps.
- Sections older than 90 days are re-checked (source still up? changed?) lazily when selected.
- Crawl budget per run is capped (default 5 templates) to stay polite and fast.

## MCP tools (section_forge.library)

| Tool | Purpose |
|---|---|
| `search_sections(slot, content_shape, mood, project_id, k)` | Scored, filtered candidates |
| `get_spec(section_id)` | Full section spec + screenshot paths |
| `upsert_section(capture)` | Add/upgrade a section after capture |
| `record_usage(project_id, selections)` | Write usage after build |
| `check_novelty(project_id, plan)` | Fingerprint + distance to past builds |
| `coverage_report(category)` | Gaps to crawl |
