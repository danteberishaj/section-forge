"""`sf research …`: the design-research pipeline."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Optional

import typer

research_app = typer.Typer(help="Design research: brief → slots → library (+ gap crawls) → section plan.", no_args_is_help=True)


def _picks(values: list[str]) -> dict[str, str]:
    out = {}
    for v in values:
        if "=" not in v:
            raise typer.BadParameter(f"--pick takes slot=section_id, got {v!r}")
        k, val = v.split("=", 1)
        out[k.strip()] = val.strip()
    return out


@research_app.command("slots")
def slots_cmd(brief: Annotated[Path, typer.Argument(help="brief.json")]) -> None:
    """Show the slots the brief can fill, their content shapes, and the mood tags."""
    from section_forge.research import brief as B

    b = B.load_brief(brief)
    d = B.derive_slots(b)
    mood, avoid = B.mood_tags(b)
    typer.echo(f"arc: {d['arc']} · Framer category: {B.site_type(b)[0]} · mood: {', '.join(mood)} · avoid: {', '.join(avoid)}")
    for route, slots in d["pages"].items():
        typer.echo(f"\n{route}")
        for s in slots:
            typer.echo(f"  {s.position:>2} {s.slot:<13} {s.search:<26} {json.dumps(s.content_shape)}" + (f"  [{s.interaction}]" if s.interaction else ""))
    for x in d["dropped"]:
        typer.echo(f"  left out: {x['page']} {x['slot']} ({x['reason']})")


@research_app.command("concept")
def concept_cmd(
    brief: Annotated[Path, typer.Argument(help="brief.json")],
    out: Annotated[Optional[Path], typer.Option(help="Plan folder (default projects/<project>/plan)")] = None,
    pick: Annotated[Optional[str], typer.Option(help="Pick this concept id in an existing concept.json (sets picked_by user)")] = None,
    force: Annotated[bool, typer.Option(help="Redraft even if concept.json exists")] = False,
) -> None:
    """Draft three contrasting creative concepts (plan/concept.json + concept.md), or change the pick."""
    from section_forge.research import brief as B
    from section_forge.research import concept as CO
    from section_forge.research.pipeline import plan_dir_for

    b = B.load_brief(brief)
    plan_dir = plan_dir_for(b, brief, out)
    doc = CO.load(plan_dir)
    if pick:
        if not doc:
            raise typer.BadParameter("no concept.json yet: run without --pick first")
        if pick not in {c["id"] for c in doc["concepts"]}:
            raise typer.BadParameter(f"{pick} is not one of {', '.join(c['id'] for c in doc['concepts'])}")
        doc.update(picked=pick, picked_by="user")
    elif doc and not force:
        typer.echo(f"{plan_dir / 'concept.json'} exists (picked {doc['picked']} by {doc['picked_by']}); --force to redraft")
        raise typer.Exit(0)
    else:
        doc = CO.draft(b, projects_root=Path("projects"))
        forced = (b.get("creative") or {}).get("concept")
        if forced and forced in CO.TERRITORIES and forced not in {c["id"] for c in doc["concepts"]}:
            doc["concepts"][-1] = CO._concept(forced, CO.fit_score(forced, CO._brief_words(b), CO._avoid_words(b), doc["boldness"],
                                                                  doc["recent_territories"]), b, doc["boldness"])
        if forced in {c["id"] for c in doc["concepts"]}:
            doc.update(picked=forced, picked_by="user")
    errors = CO.write(plan_dir, doc)
    if errors:
        typer.echo("\n".join(errors), err=True)
        raise typer.Exit(1)
    typer.echo(f"boldness {doc['boldness']} · recent: {', '.join(doc['recent_territories']) or '-'}")
    for c in doc["concepts"]:
        typer.echo(f"  {'→' if c['id'] == doc['picked'] else ' '} {c['id']:<14} fit {c['fit']:+.2f}  {c['name']}: {', '.join(c['moves'])}")
    typer.echo(f"wrote {plan_dir / 'concept.md'}: rewrite the concepts for this brief, pick the boldest that fits, set picked_by agent")


@research_app.command("run")
def run_cmd(
    brief: Annotated[Path, typer.Argument(help="brief.json")],
    out: Annotated[Optional[Path], typer.Option(help="Plan folder (default projects/<project>/plan)")] = None,
    crawl: Annotated[bool, typer.Option("--crawl/--no-crawl", help="Crawl Framer for gap slots")] = True,
    budget: Annotated[int, typer.Option(help="Max templates to crawl")] = 6,
    pick: Annotated[Optional[list[str]], typer.Option(help="Force a section for a slot: slot=section_id (repeatable)")] = None,
) -> None:
    """Search the library, crawl only for gaps, and write the draft section plan."""
    from section_forge.research.compose import PickError
    from section_forge.research.pipeline import run

    try:
        r = run(brief, out=out, crawl=crawl, budget=budget, picks=_picks(pick or []), log=typer.echo)
    except PickError as e:
        typer.echo(f"pick rejected: {e}", err=True)
        raise typer.Exit(2)
    plan = r["plan"]
    n = plan["novelty"]
    typer.echo(f"\nplan → {r['plan_dir']}")
    for page in plan["pages"]:
        typer.echo(f"{page['route']}: " + " → ".join(f"{s['slot']}[{(s['source_template'] or '?')[:14]}]" for s in page["sections"]))
    typer.echo(f"gaps before {plan['research']['gaps_before'] or '-'} · crawled {plan['research']['crawled_templates']} · "
               f"gaps left {plan['research']['gaps_after'] or '-'}")
    typer.echo(f"novelty {n['score']:.2f} (τ {n['threshold']}) → {'passed' if n['passed'] else 'NOT passed'}"
               + (f" · unfilled: {', '.join(u['slot'] for u in plan['unfilled'])}" if plan["unfilled"] else ""))


@research_app.command("render")
def render_cmd(
    plan: Annotated[Path, typer.Argument(help="section-plan.json (after editing fit notes or picks by hand)")],
    brief: Annotated[Optional[Path], typer.Option(help="brief.json (default: ../brief.json next to the plan folder)")] = None,
) -> None:
    """Validate a hand-edited plan and re-render section-plan.md and image-report.md from it."""
    from section_forge.research import brief as B
    from section_forge.research.pipeline import render

    plan_doc = json.loads(plan.read_text(encoding="utf-8"))
    brief_path = brief or plan.parent.parent / "brief.json"
    if not brief_path.exists():
        raise typer.BadParameter(f"No brief at {brief_path}; pass --brief")
    errors = render(plan.parent, plan_doc, B.load_brief(brief_path))
    for e in errors:
        typer.echo(f"  {e}")
    typer.echo(f"rendered {plan.parent / 'section-plan.md'}" if not errors else f"{len(errors)} error(s); nothing rendered")
    raise typer.Exit(1 if errors else 0)


@research_app.command("validate")
def validate_cmd(plan: Annotated[Path, typer.Argument(help="section-plan.json")]) -> None:
    """Check a section plan against schemas/section-plan.schema.json."""
    from section_forge.research.pipeline import validate_plan

    errors = validate_plan(plan)
    for e in errors:
        typer.echo(f"  {e}")
    typer.echo("valid" if not errors else f"{len(errors)} error(s)")
    raise typer.Exit(1 if errors else 0)
