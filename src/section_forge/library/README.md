# section_forge.library

The Section Library: SQLite ([schema.sql](schema.sql)) with local feature vectors, exposed as the `section-library` MCP server. Design, scoring and rules: [docs/RAG.md](../../../docs/RAG.md).

| File | Role |
|---|---|
| `db.py` | `Library` (SQLite file under `SF_DATA`, default `./data`), vector BLOBs, path helpers |
| `features.py` | Visual / structure / content vectors, similarities, mood tags |
| `ingest.py` | Crawl runs, segment folders and deep captures → library; `mark_verified`, `rate_section` |
| `search.py` | `search_sections` (hard filters, scoring, MMR), `coverage_report` |
| `novelty.py` | Fingerprints, `check_novelty`, plan rules, `record_usage` |
| `specs.py` | `get_spec` |
| `server.py` | MCP server (mcp 2.x `MCPServer`, stdio) |
| `cli.py` | `sf library ingest / search / coverage / show / rate / serve` |

```
uv run sf library ingest data/crawls/<run>          # after sf capture crawl
uv run sf library ingest data/captures/<id>         # after sf capture section
uv run sf library search "features|services" --mood dark,airy --shape '{"items":3}'
uv run sf library coverage
```

Claude Code starts the server from [`.mcp.json`](../../../.mcp.json). The Agent SDK harness (M5) uses the same command.
