"""Section detail for the skills: row, source, files, and a compact view of the deep capture or spec."""

from __future__ import annotations

import json
from pathlib import Path

from section_forge.library.db import Library
from section_forge.library.search import quality_of


def get_spec(lib: Library, section_id: str) -> dict:
    s = lib.section(section_id)
    if not s:
        raise KeyError(f"Unknown section {section_id}")
    src = lib.source(s["source_site_id"])
    quality, q_from = quality_of(s, src)
    out = {
        "section": {k: s[k] for k in ("id", "archetype", "archetype_by", "name", "heading", "position", "page_url", "selector",
                                      "width", "height", "capture_depth", "rubric_score", "rubric_notes", "captured_at", "verified_at")},
        "tags": s["tags"], "outline": s["outline"], "quality": {"value": round(quality, 3), "from": q_from},
        "source": src,
        "files": {"screenshot": lib.abs(s["screenshot"]), "capture_dir": lib.abs(s["capture_path"]), "spec": lib.abs(s["spec_path"])},
        "usage": [dict(r) for r in lib.db.execute(
            "SELECT u.project_id, u.page, u.slot, u.operators, u.used_at FROM usage u WHERE u.section_id = ? ORDER BY used_at DESC",
            (section_id,)).fetchall()],
        "spec": None, "capture": None,
    }
    if s["spec_path"] and Path(lib.abs(s["spec_path"])).exists():
        out["spec"] = json.loads(Path(lib.abs(s["spec_path"])).read_text(encoding="utf-8"))
    if s["capture_path"] and (Path(lib.abs(s["capture_path"])) / "capture.json").exists():
        cdir = Path(lib.abs(s["capture_path"]))
        data = json.loads((cdir / "capture.json").read_text(encoding="utf-8"))
        out["capture"] = {
            "meta": data["meta"],
            "screenshots": {bp: str(cdir / v["screenshot"]) for bp, v in data["breakpoints"].items()},
            "tokens": {bp: v["tokens"] for bp, v in data["breakpoints"].items()},
            "hidden": {bp: len(v.get("hidden", [])) for bp, v in data["breakpoints"].items()},
            "states": {"hover": len(data.get("states", {}).get("hover", {})), "hover_timing": data.get("states", {}).get("hover_timing"),
                       "active": len(data.get("states", {}).get("active", {}))},
            "motion": {"trigger": data.get("motion", {}).get("trigger"),
                       "entrance": [{k: e[k] for k in ("element", "property", "from", "to", "start_ms", "duration_ms")} for e in data.get("motion", {}).get("entrance", [])],
                       "scroll": [{"element": e["element"], "property": e["property"]} for e in data.get("motion", {}).get("scroll", [])],
                       "animations": [{"name": a["name"], "target": a["target"], **a["timing"]} for a in data.get("motion", {}).get("animations", [])]},
            "a11y": {"focus_stops": len(data.get("a11y", {}).get("focus_order", [])),
                     "axe_violations": [v["id"] for v in data.get("a11y", {}).get("axe", {}).get("violations", [])]},
            "stress": data.get("stress"),
            "full": str(cdir / "capture.json"),
        }
    return out
