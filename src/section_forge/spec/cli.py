"""sf spec …"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Optional

import typer

spec_app = typer.Typer(help="Section specs: deep capture → spec → grey-box rebuild + wireframe diff.", no_args_is_help=True)


@spec_app.command("run")
def run_cmd(
    ids: Annotated[Optional[list[str]], typer.Argument(help="Library section ids")] = None,
    plan: Annotated[Optional[Path], typer.Option(help="section-plan.json: spec every section it uses")] = None,
    recapture: Annotated[bool, typer.Option(help="Capture again even if a capture with wireframes exists")] = False,
    out: Annotated[Optional[Path], typer.Option(help="Write a JSON summary here")] = None,
) -> None:
    """Capture, spec and verify sections; verified ones are marked in the library."""
    from section_forge.spec.pipeline import plan_section_ids, run

    todo = list(ids or [])
    if plan:
        todo += [i for i in plan_section_ids(plan) if i not in todo]
    if not todo:
        typer.echo("give section ids or --plan")
        raise typer.Exit(2)
    results = run(todo, recapture=recapture, log=typer.echo)
    ok = sum(r.get("verified", False) for r in results)
    typer.echo(f"\n{ok}/{len(results)} verified")
    for r in results:
        bps = " ".join(f"{bp}:{'✓' if v['passed'] else '✗'}" for bp, v in (r.get("breakpoints") or {}).items())
        typer.echo(f"  {'✓' if r.get('verified') else '✗'} {r['id']} {r.get('archetype', '')} {r.get('template', '')} {bps} {r.get('error', '')}")
    if out:
        out.write_text(json.dumps(results, indent=1), encoding="utf-8")
    raise typer.Exit(0 if ok == len(results) else 1)


@spec_app.command("build")
def build_cmd(
    capture_dir: Annotated[Path, typer.Argument(help="A capture folder (capture.json)")],
    section_id: Annotated[Optional[str], typer.Option(help="Spec id (default: the capture's library id)")] = None,
    archetype: Annotated[str, typer.Option()] = "unknown",
) -> None:
    """Write spec.json from a capture without verifying it."""
    from section_forge.library.ingest import section_id as sid
    from section_forge.research.brief import validate
    from section_forge.spec.build import build_spec

    cap = json.loads((capture_dir / "capture.json").read_text(encoding="utf-8"))
    spec = build_spec(cap, section_id or sid(cap["meta"]["url"], cap["meta"]["selector"]), archetype)
    (capture_dir / "spec.json").write_text(json.dumps(spec, indent=1, ensure_ascii=False), encoding="utf-8")
    errs = validate(spec, "section-spec.schema.json")
    typer.echo(f"wrote {capture_dir / 'spec.json'}" + (f" — {len(errs)} schema errors: {errs[:3]}" if errs else " (valid)"))


@spec_app.command("verify")
def verify_cmd(capture_dir: Annotated[Path, typer.Argument(help="A capture folder with spec.json")]) -> None:
    """Grey-box the spec at each breakpoint and diff its wireframe against the source's."""
    from section_forge.spec.check import verify_spec

    spec = json.loads((capture_dir / "spec.json").read_text(encoding="utf-8"))
    r = verify_spec(spec, capture_dir)
    for bp, v in r["breakpoints"].items():
        d = v.get("diff") or {}
        typer.echo(f"  {bp:>5} {'pass' if v['passed'] else 'FAIL'}  edge {d.get('edge_pct')}%  worst tile {d.get('tile_edge_pct')}%  "
                   f"ssim {d.get('ssim')}  {v.get('error', '')}")
    typer.echo(f"report: {capture_dir / 'verify' / 'verify-report.json'}")
    raise typer.Exit(0 if r["passed"] else 1)


@spec_app.command("validate")
def validate_cmd(path: Annotated[Path, typer.Argument(help="spec.json")]) -> None:
    from section_forge.research.brief import validate

    errs = validate(json.loads(path.read_text(encoding="utf-8")), "section-spec.schema.json")
    typer.echo("valid" if not errs else "\n".join(errs))
    raise typer.Exit(0 if not errs else 1)
