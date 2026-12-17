"""`sf library …` commands (the same operations the MCP server exposes, for people and scripts)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Optional

import typer

library_app = typer.Typer(help="Section Library: ingest, search, coverage, MCP server.", no_args_is_help=True)


def _lib():
    from section_forge.library.db import Library
    return Library()


def _print(obj) -> None:
    typer.echo(json.dumps(obj, indent=2, ensure_ascii=False, default=str))


@library_app.command("ingest")
def ingest_cmd(
    path: Annotated[Path, typer.Argument(help="Crawl run folder (index.json), capture folder (capture.json) or segment folder (sections.json)")],
    url: Annotated[Optional[str], typer.Option(help="Page URL, for a segment folder")] = None,
    archetype: Annotated[Optional[str], typer.Option(help="Correct the archetype, for a capture folder")] = None,
) -> None:
    """Add crawl results or a deep capture to the library."""
    from section_forge.library import ingest

    with _lib() as lib:
        if (path / "index.json").exists():
            r = ingest.ingest_crawl(lib, path)
            typer.echo(f"{len(r['sections'])} sections from {len(r['sources'])} sources")
        elif (path / "capture.json").exists():
            typer.echo(f"captured: {ingest.ingest_capture(lib, path, archetype)}")
        elif (path / "sections.json").exists():
            if not url:
                raise typer.BadParameter("--url is needed for a segment folder")
            r = ingest.ingest_segments(lib, path, url)
            typer.echo(f"{len(r['sections'])} sections")
        else:
            raise typer.BadParameter(f"No index.json, capture.json or sections.json in {path}")


@library_app.command("search")
def search_cmd(
    slot: Annotated[str, typer.Argument(help="Archetype, or several joined with |")],
    mood: Annotated[str, typer.Option(help="Comma-separated mood tags")] = "",
    avoid: Annotated[str, typer.Option(help="Comma-separated tags to avoid")] = "",
    shape: Annotated[str, typer.Option(help='Content shape JSON, e.g. {"items":3,"images":1}')] = "",
    project: Annotated[Optional[str], typer.Option(help="Project id (excludes its own usage from penalties)")] = None,
    selected: Annotated[str, typer.Option(help="Comma-separated section ids already in the plan")] = "",
    k: Annotated[int, typer.Option("-k", "--k", help="How many")] = 10,
    boldness: Annotated[str, typer.Option(help="safe | bold | wild: how much bold-looking sections are favoured")] = "bold",
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Scored candidates for a slot."""
    from section_forge.library.search import search_sections

    with _lib() as lib:
        r = search_sections(lib, slot, content_shape=json.loads(shape) if shape else None,
                            mood=[m for m in mood.split(",") if m], project_id=project,
                            selected=[s for s in selected.split(",") if s], k=k, avoid=[a for a in avoid.split(",") if a],
                            boldness=boldness)
    if as_json:
        return _print(r)
    typer.echo(f"{r['eligible']} eligible · excluded {r['excluded']}" + ("  ⚠ gap: crawl for more" if r["gap"] else ""))
    for c in r["candidates"]:
        comp = c["components"]
        typer.echo(f"  {c['score']:+.3f}  {c['section_id']}  {c['archetype']:<12} {(c['source']['template'] or '')[:22]:<22} "
                   f"fit {comp['fit']:.2f} q {comp['quality']:.2f} sim {comp['similarity_to_selected']:.2f}  {' '.join(c['tags'][:5])}")


@library_app.command("coverage")
def coverage_cmd(category: Annotated[Optional[str], typer.Option()] = None,
                 as_json: Annotated[bool, typer.Option("--json")] = False) -> None:
    """Sections per archetype and the gaps worth crawling."""
    from section_forge.library.search import coverage_report

    with _lib() as lib:
        r = coverage_report(lib, category)
    if as_json:
        return _print(r)
    typer.echo(f"{r['totals']['sections']} sections from {r['totals']['sources']} sources")
    for a, v in r["archetypes"].items():
        typer.echo(f"  {a:<13} {v['eligible']:>4} eligible  {v['sources']:>3} sources  {v['verified']:>3} verified  {'gap' if v['gap'] else ''}")


@library_app.command("show")
def show_cmd(section_id: str) -> None:
    """Everything known about one section."""
    from section_forge.library.specs import get_spec

    with _lib() as lib:
        _print(get_spec(lib, section_id))


@library_app.command("rate")
def rate_cmd(section_id: str, score: Annotated[Optional[float], typer.Option()] = None,
             notes: Annotated[Optional[str], typer.Option()] = None, tags: Annotated[str, typer.Option()] = "",
             archetype: Annotated[Optional[str], typer.Option()] = None) -> None:
    """Store a rubric score / notes / tags / corrected archetype."""
    from section_forge.library.ingest import rate_section

    with _lib() as lib:
        s = rate_section(lib, section_id, score, notes, [t for t in tags.split(",") if t] or None, archetype)
    _print({k: s[k] for k in ("id", "archetype", "rubric_score", "rubric_notes", "tags")})


@library_app.command("expressive")
def expressive_cmd(force: Annotated[bool, typer.Option(help="Re-measure every section")] = False,
                   archetype: Annotated[Optional[str], typer.Option(help="Only list this archetype")] = None,
                   top: Annotated[int, typer.Option(help="How many of the boldest and plainest to list")] = 8) -> None:
    """Measure how bold each section looks (library/expressive.py) and list the boldest and plainest."""
    from section_forge.library import expressive as X

    with _lib() as lib:
        n = X.backfill(lib, force=force)
        sc = X.scores(lib)
        rows = {r["id"]: r for r in lib.db.execute("SELECT id, archetype, name FROM section").fetchall()}
    items = sorted(((v, k) for k, v in sc.items() if not archetype or rows[k]["archetype"] == archetype), reverse=True)
    fmt = lambda v, k: {"id": k, "archetype": rows[k]["archetype"], "name": rows[k]["name"], "expressive": v, "label": X.label(v)}
    _print({"measured_now": n, "sections": len(sc), "set_pieces": sum(v >= X.SET_PIECE for v in sc.values()),
            "boldest": [fmt(v, k) for v, k in items[:top]], "plainest": [fmt(v, k) for v, k in items[-top:]]})


@library_app.command("serve")
def serve_cmd() -> None:
    """Run the MCP server on stdio (Claude Code / the Agent SDK start this themselves via .mcp.json)."""
    from section_forge.library.server import main

    main()
