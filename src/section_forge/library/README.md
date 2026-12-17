# section_forge.library

The Section Library: SQLite ([schema.sql](schema.sql)) with local feature vectors, exposed as the `section-library` MCP server. Design, scoring and rules: [docs/RAG.md](../../../docs/RAG.md).

| File | Role |
|---|---|
| `db.py` | `Library` (SQLite file under `SF_DATA`, default `./data`), vector BLOBs, path helpers |
| `features.py` | Visual / structure / content vectors, similarities, mood tags |
| `expressive.py` | How bold a section looks, from its screenshot's first screen (scale of forms, colour, contrast spread, asymmetry, focus), as a library percentile 0–1; ≥ 0.65 is a set piece. Agent tags `set-piece` / `plain` override it |
| `ingest.py` | Crawl runs, segment folders and deep captures → library; `mark_verified`, `rate_section` |
| `search.py` | `search_sections` (hard filters, scoring, MMR; `boldness` safe/bold/wild weights expressiveness 0 / 0.30 / 0.50), `coverage_report` |
| `novelty.py` | Fingerprints, `check_novelty`, plan rules, `record_usage` |
| `specs.py` | `get_spec` |
| `server.py` | MCP server (mcp 2.x `MCPServer`, stdio) |
| `cli.py` | `sf library ingest / search / coverage / show / rate / expressive / serve` |

```
uv run sf library ingest data/crawls/<run>          # after sf capture crawl
uv run sf library ingest data/captures/<id>         # after sf capture section
uv run sf library search "features|services" --mood dark,airy --shape '{"items":3}'
uv run sf library coverage
uv run sf library expressive --archetype hero      # measure any missing, list the boldest and plainest
```

Claude Code starts the server from [`.mcp.json`](../../../.mcp.json). The Agent SDK harness (M5) uses the same command.
