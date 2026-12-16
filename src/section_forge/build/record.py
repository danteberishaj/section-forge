"""Record a shipped build in the library: sections + operators + token profile (novelty) and the palette used."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from section_forge.library import novelty
from section_forge.library.db import Library


def usage_plan(plan: dict, system: dict) -> dict:
    return {"pages": {p.get("route", "/").strip("/") or "home": [
        {"section_id": s["section_id"], "slot": s["slot"], "operators": s.get("variation_operators") or []} for s in p["sections"]]
        for p in plan["pages"]}, "token_profile": system["token_profile"]}


def record(project_dir: Path) -> dict:
    project_dir = Path(project_dir)
    qa = project_dir / "build" / "qa" / "report.json"
    if not qa.exists() or not json.loads(qa.read_text(encoding="utf-8"))["passed"]:
        raise RuntimeError("the QA gate has not passed: run `sf build qa` first")
    brief_text = (project_dir / "brief.json").read_text(encoding="utf-8")
    brief = json.loads(brief_text)
    plan = json.loads((project_dir / "plan" / "section-plan.json").read_text(encoding="utf-8"))
    system = json.loads((project_dir / "plan" / "design-system.json").read_text(encoding="utf-8"))
    palette = json.loads((project_dir / "plan" / "palette.json").read_text(encoding="utf-8"))
    with Library() as lib:
        out = novelty.record_usage(lib, plan["project"], usage_plan(plan, system), name=brief["product"]["name"],
                                   category=brief.get("category"), brief_hash=hashlib.sha256(brief_text.encode()).hexdigest()[:16])
    from section_forge.palette.pipeline import record_use
    record_use(palette["project"], palette["chosen"]["id"])
    return {"usage": out, "palette": palette["chosen"]["id"]}
