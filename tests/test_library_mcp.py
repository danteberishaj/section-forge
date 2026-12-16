"""MCP server: in-process and over stdio, plus capture → library → verified (browser)."""

import json
import sys

import anyio
import pytest
from mcp import Client, StdioServerParameters

from section_forge.capture.section import CaptureOptions, capture_section
from section_forge.library import ingest
from section_forge.library.db import Library
from test_library import site

TOOLS = {"search_sections", "get_spec", "upsert_section", "rate_section", "check_novelty", "record_usage", "coverage_report"}


def _json(result):
    assert not result.is_error, result.content[0].text
    return json.loads(result.content[0].text)


@pytest.fixture
def seeded(tmp_path, monkeypatch):
    monkeypatch.setenv("SF_DATA", str(tmp_path / "data"))
    with Library() as lib:
        for n in ("alpha", "beta", "gamma"):
            site(lib, tmp_path, n)
    return tmp_path / "data"


def test_tools_in_process(seeded):
    from section_forge.library.server import server

    async def run():
        async with Client(server) as c:
            assert {t.name for t in (await c.list_tools()).tools} == TOOLS
            found = _json(await c.call_tool("search_sections", {"slot": "hero", "mood": ["light"], "k": 5}))
            assert len(found["candidates"]) == 3
            first = found["candidates"][0]["section_id"]
            spec = _json(await c.call_tool("get_spec", {"section_id": first}))
            assert spec["section"]["archetype"] == "hero" and spec["files"]["screenshot"].endswith("shallow.png")
            rated = _json(await c.call_tool("rate_section", {"section_id": first, "score": 91, "tags": ["editorial"]}))
            assert rated["rubric_score"] == 91
            again = _json(await c.call_tool("search_sections", {"slot": "hero", "mood": ["editorial"]}))
            assert again["candidates"][0]["section_id"] == first and again["candidates"][0]["components"]["quality_from"] == "rubric"
            plan = {"pages": {"home": [{"section_id": c["section_id"], "slot": "hero"} for c in found["candidates"]]}}
            assert _json(await c.call_tool("check_novelty", {"plan": plan, "project_id": "p1"}))["ok"] is True
            _json(await c.call_tool("record_usage", {"project_id": "p1", "plan": plan, "category": "saas"}))
            after = _json(await c.call_tool("search_sections", {"slot": "hero", "project_id": "p2"}))
            assert after["eligible"] == 0 and after["excluded"]["used_recently"] == 3
            bad = await c.call_tool("get_spec", {"section_id": "nope"})
            assert bad.is_error and "Unknown section nope" in bad.content[0].text

    anyio.run(run)


def test_stdio_server(seeded):
    async def run():
        params = StdioServerParameters(command=sys.executable, args=["-m", "section_forge.library.server"],
                                       env={"SF_DATA": str(seeded)})
        async with Client(params) as c:
            assert {t.name for t in (await c.list_tools()).tools} == TOOLS
            cov = _json(await c.call_tool("coverage_report", {"min_candidates": 3}))
            assert cov["totals"] == {"sections": 15, "sources": 3}

    anyio.run(run)


@pytest.mark.browser
def test_capture_upgrades_section_and_verify_marks_it(fixture_server, tmp_path, monkeypatch):
    monkeypatch.setenv("SF_DATA", str(tmp_path / "data"))
    cap = capture_section(f"{fixture_server}/capture/page.html", "#features", tmp_path / "caps",
                          CaptureOptions(breakpoints=(1440, 390), states=False, a11y=False, stress=False))
    with Library() as lib:
        sid = ingest.ingest_capture(lib, cap.dir, archetype="features")
        s = lib.section(sid)
        assert s["capture_depth"] == "captured" and s["archetype"] == "features"
        assert {"motion:loop", "motion:scroll-linked"} <= set(s["tags"]["auto"])
        assert lib.vectors("visual", [sid]) and lib.vectors("structure", [sid])
        report = tmp_path / "report.json"
        report.write_text(json.dumps({"passed": False}))
        assert ingest.mark_verified(lib, sid, report) is False
        report.write_text(json.dumps({"passed": True}))
        assert ingest.mark_verified(lib, sid, report) is True
        assert lib.section(sid)["capture_depth"] == "verified"
        # A later shallow re-ingest of the same page never downgrades it.
        ingest.ingest_capture(lib, cap.dir)
        assert lib.section(sid)["capture_depth"] == "verified"
