"""brief.json → plan/: candidates (with contact sheets), section-plan.json/.md, image-report.md."""

from __future__ import annotations

import json
from pathlib import Path

from section_forge.library.db import Library

from . import brief as B
from . import concept as CO
from . import creative as CR
from .compose import compose, dumps
from .gather import CrawlFn, default_crawl, gather, write_candidates
from .report import image_report_md, section_plan_md


def plan_dir_for(brief: dict, brief_path: Path, out: str | Path | None) -> Path:
    if out:
        return Path(out)
    if brief_path.parent.name == brief["project"]:  # projects/<name>/brief.json
        return brief_path.parent / "plan"
    return Path("projects") / brief["project"] / "plan"


def run(brief_path: str | Path, *, out: str | Path | None = None, crawl: bool = True, crawl_fn: CrawlFn | None = None,
        budget: int = 6, picks: dict[str, str] | None = None, tau: float | None = None, log=print) -> dict:
    brief_path = Path(brief_path)
    brief = B.load_brief(brief_path)
    plan_dir = plan_dir_for(brief, brief_path, out)
    plan_dir.mkdir(parents=True, exist_ok=True)
    direction = B.load_direction(plan_dir)
    mood, avoid = B.mood_tags(brief, direction)
    boldness = CR.level(brief)
    concept = CO.picked(CO.load(plan_dir))
    if concept and not (direction or {}).get("mood_tags"):
        mood = list(dict.fromkeys(mood + concept.get("mood_tags", [])))
        avoid = [t for t in avoid if t not in mood]
    framer_cat, _ = B.site_type(brief)
    derived = B.derive_slots(brief)
    all_slots = [s for slots in derived["pages"].values() for s in slots]

    with Library() as lib:
        fn = (crawl_fn or (lambda lists, cat, n, skip: default_crawl(lists, cat, n, skip, log=log))) if crawl else None
        gathered = gather(lib, all_slots, project_id=brief["project"], mood=mood, avoid=avoid, framer_category=framer_cat,
                          crawl=fn, budget=budget, log=log)
        write_candidates(plan_dir, all_slots, gathered)
        kw = {"tau": tau} if tau is not None else {}
        plan = compose(lib, derived["pages"], brief=brief, project_id=brief["project"], mood=mood, avoid=avoid, picks=picks,
                       density=(direction or {}).get("density"), boldness=boldness, concept=concept, **kw)

    plan["dropped_slots"] = derived["dropped"]
    plan["research"] = {k: gathered[k] for k in ("gaps_before", "gaps_after", "crawled_templates", "crawl_rounds")}
    errors = render(plan_dir, plan, brief)
    if errors:
        raise ValueError("Composed plan does not match schemas/section-plan.schema.json:\n  " + "\n  ".join(errors))
    return {"plan_dir": str(plan_dir), "plan": plan}


def render(plan_dir: Path, plan: dict, brief: dict) -> list[str]:
    """Validate, then write section-plan.json/.md and image-report.md. Returns schema errors (nothing written if any)."""
    errors = B.validate(plan, "section-plan.schema.json")
    if errors:
        return errors
    (plan_dir / "section-plan.json").write_text(dumps(plan), encoding="utf-8")
    direction_md = (plan_dir / "direction.md").read_text(encoding="utf-8") if (plan_dir / "direction.md").exists() else None
    (plan_dir / "section-plan.md").write_text(section_plan_md(plan, brief, plan_dir, plan.get("research"), direction_md), encoding="utf-8")
    (plan_dir / "image-report.md").write_text(image_report_md(plan, brief), encoding="utf-8")
    return []


def validate_plan(path: str | Path) -> list[str]:
    return B.validate(json.loads(Path(path).read_text(encoding="utf-8")), "section-plan.schema.json")
