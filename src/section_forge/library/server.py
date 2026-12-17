"""Section Library MCP server (stdio): `uv run sf library serve`.

Every tool opens the SQLite file for the call, so the server holds no state between calls.
"""

from __future__ import annotations

import functools
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from section_forge.library import ingest, novelty, search, specs
from section_forge.library.db import Library

INSTRUCTIONS = """Section Library for Section Forge. Search it before any crawl.
Typical order: coverage_report → search_sections per slot (pass already chosen ids in `selected`) → rate_section for
candidates you scored → check_novelty on the whole plan → (after the build) record_usage.
Slots are archetypes: nav, hero, logos, features, services, work, about, stats, process, testimonials, pricing, faq,
team, blog, integrations, comparison, contact, cta, footer ("features|services" searches both).
Mood tags: dark/light/mid-tone, muted/vivid/balanced-colour, warm/cool/neutral-temp, airy/dense/medium-density,
image-led/text-led/mixed-media/video, motion:none/subtle/rich/scroll-linked/loop, display-type, plus tags you added."""

server = MCPServer("section-library", instructions=INSTRUCTIONS)


def expected_errors(fn):
    """Report bad ids, paths and arguments to the agent with their message instead of a generic failure."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except (KeyError, ValueError, FileNotFoundError) as e:
            raise ToolError(f"{type(e).__name__}: {e}") from e
    return wrapper


@server.tool()
@expected_errors
def search_sections(slot: str, content_shape: dict[str, Any] | None = None, mood: list[str] | None = None,
                    project_id: str | None = None, selected: list[str] | None = None, plan_size: int = 7,
                    category: str | None = None, k: int = 20, include_excluded: bool = False,
                    avoid: list[str] | None = None, boldness: str = "bold") -> dict:
    """Scored candidates for one page slot, after the anti-repetition rules.

    content_shape: what the user's content needs, e.g. {"headings": 1, "items": 3, "words": 60, "images": 1, "price": true}.
    mood / avoid: tags wanted / not wanted (dark, light, muted, vivid, warm, cool, airy, dense, image-led, text-led, motion:rich, …).
    selected: section ids already picked for this plan (keeps the page varied and caps any one source at 40%).
    boldness: safe | bold | wild (the brief's creative.boldness): how much bold-looking sections are favoured;
    every candidate carries `components.expressive` (0–1, its percentile boldness in the library).
    Sections used in the last 5 projects are excluded. Returns `gap: true` when fewer than 6 candidates remain."""
    with Library() as lib:
        return search.search_sections(lib, slot, content_shape=content_shape, mood=mood, project_id=project_id,
                                      selected=selected, plan_size=plan_size, category=category, k=k,
                                      include_excluded=include_excluded, avoid=avoid, boldness=boldness)


@server.tool()
@expected_errors
def get_spec(section_id: str) -> dict:
    """Everything known about one section: source, outline, tags, quality, screenshot and capture paths, usage
    history, the spec (once reverse-engineered) or a compact summary of the deep capture."""
    with Library() as lib:
        return specs.get_spec(lib, section_id)


@server.tool()
@expected_errors
def upsert_section(capture_dir: str | None = None, crawl_run_dir: str | None = None, archetype: str | None = None,
                   verify_report: str | None = None, spec_path: str | None = None, section_id: str | None = None) -> dict:
    """Add or upgrade sections. One of:
    crawl_run_dir: a `sf capture crawl` run folder → all its sections (shallow).
    capture_dir: a `sf capture section` folder → that section becomes `captured` (optionally fix its archetype).
    section_id + verify_report (+ spec_path): mark verified when the report passed."""
    with Library() as lib:
        if crawl_run_dir:
            r = ingest.ingest_crawl(lib, crawl_run_dir)
            return {"sources": len(r["sources"]), "sections": len(r["sections"]), "section_ids": r["sections"]}
        if capture_dir:
            return {"section_id": ingest.ingest_capture(lib, capture_dir, archetype)}
        if section_id and verify_report:
            return {"section_id": section_id, "verified": ingest.mark_verified(lib, section_id, verify_report, spec_path)}
    raise ValueError("Pass crawl_run_dir, capture_dir, or section_id + verify_report")


@server.tool()
@expected_errors
def rate_section(section_id: str, score: float | None = None, notes: str | None = None, tags: list[str] | None = None,
                 archetype: str | None = None) -> dict:
    """Cache your rubric result for a section (score 0–100, short notes, mood tags you saw, corrected archetype),
    so later builds reuse it instead of re-scoring."""
    with Library() as lib:
        s = ingest.rate_section(lib, section_id, score, notes, tags, archetype)
        return {k: s[k] for k in ("id", "archetype", "rubric_score", "rubric_notes", "tags")}


@server.tool()
@expected_errors
def check_novelty(plan: dict[str, Any], project_id: str | None = None, tau: float = novelty.TAU,
                  category: str | None = None) -> dict:
    """Compare a section plan with every past build. plan = {"pages": {"home": [{"section_id", "slot", "operators"}]},
    "token_profile": {...optional}}. ok=false if novelty < tau or a plan rule fails (≥3 sources per page, ≤40% per
    source, nothing from the last 5 projects). `suggest_swap` names the section to replace first."""
    with Library() as lib:
        return novelty.check_novelty(lib, project_id, plan, tau, category)


@server.tool()
@expected_errors
def record_usage(project_id: str, plan: dict[str, Any], name: str | None = None, category: str | None = None,
                 brief_hash: str | None = None) -> dict:
    """After a build ships: record which sections (and variation operators) it used and store its fingerprint."""
    with Library() as lib:
        return novelty.record_usage(lib, project_id, plan, name=name, category=category, brief_hash=brief_hash)


@server.tool()
@expected_errors
def coverage_report(category: str | None = None, project_id: str | None = None, min_candidates: int = 6) -> dict:
    """Per archetype: eligible, fresh (<90 days) and verified sections and distinct sources. `gaps` lists the
    archetypes worth crawling for (fewer than min_candidates fresh, or fewer than 3 sources)."""
    with Library() as lib:
        return search.coverage_report(lib, category, project_id, min_candidates)


def main() -> None:
    server.run("stdio")


if __name__ == "__main__":
    main()
