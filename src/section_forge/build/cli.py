"""sf build …"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Optional

import typer

build_app = typer.Typer(help="Build a site: scaffold → design system → section briefs → review → QA gate → record.", no_args_is_help=True)
Project = Annotated[Path, typer.Argument(help="projects/<name> (with brief.json and an approved plan/)")]


@build_app.command("init")
def init_cmd(project: Project, install: Annotated[bool, typer.Option(help="npm install")] = True,
             force: Annotated[bool, typer.Option(help="Re-copy the template over app/")] = False) -> None:
    """Copy templates/app into projects/<name>/app, write site.json from the brief, synthesise tokens."""
    from section_forge.build.scaffold import init
    init(project, install=install, force=force, log=typer.echo)


@build_app.command("tokens")
def tokens_cmd(project: Project,
               display: Annotated[Optional[str], typer.Option(help="Display font personality (see build/tokens.py FONTS)")] = None,
               body: Annotated[Optional[str], typer.Option(help="Body font personality")] = None,
               ratio: Annotated[Optional[float], typer.Option(help="Type scale ratio")] = None,
               radius: Annotated[Optional[int], typer.Option(help="Card radius px")] = None,
               display_max: Annotated[Optional[int], typer.Option(help="Largest display size px")] = None) -> None:
    """Design-system synthesis → plan/design-system.json, app/src/styles/tokens.css, app/src/app/fonts.ts."""
    from section_forge.build.tokens import write
    s = write(project, {k: v for k, v in {"display": display, "body": body, "ratio": ratio, "radius": radius,
                                    "display_max_px": display_max}.items() if v})
    for k, v in s["why"].items():
        typer.echo(f"  {k}: {v}")


@build_app.command("briefs")
def briefs_cmd(project: Project) -> None:
    """One build brief per planned section → projects/<name>/build/briefs/NN-slot.md."""
    from section_forge.build.briefs import write_briefs
    for p in write_briefs(project):
        typer.echo(f"  {p}")


@build_app.command("site")
def site_cmd(project: Project) -> None:
    """next build (static export) → projects/<name>/app/out."""
    from section_forge.build.scaffold import build
    build(project / "app", log=typer.echo)


@build_app.command("review")
def review_cmd(project: Project) -> None:
    """Screenshots at 1440/768/390 + measurable design checks → build/review/review.md (judgement is written after)."""
    from section_forge.build.review import run_review
    run_review(project, log=typer.echo)
    typer.echo(f"  wrote {project / 'build' / 'review' / 'review.md'}")


@build_app.command("qa")
def qa_cmd(project: Project, lighthouse: Annotated[bool, typer.Option(help="Run Lighthouse (mobile + desktop)")] = True) -> None:
    """The QA gate: axe, keyboard, overflow 320–1920, reduced motion, no-JS, content rules, image audit, Lighthouse."""
    from section_forge.build.qa import run_gate
    r = run_gate(project, run_lighthouse=lighthouse, log=typer.echo)
    for c in r["checks"]:
        typer.echo(f"  {'✓' if c['passed'] else '✗'} {c['id']}: {json.dumps(c['measured'], ensure_ascii=False)[:160]} {c['detail'][:200]}")
    typer.echo(f"\nQA gate: {'PASS' if r['passed'] else 'FAIL'}")
    raise typer.Exit(0 if r["passed"] else 1)


@build_app.command("record")
def record_cmd(project: Project) -> None:
    """After the gate passes: record the sections, operators and token profile used (novelty), and the palette."""
    from section_forge.build.record import record
    r = record(project)
    typer.echo(json.dumps(r, indent=1)[:800])
