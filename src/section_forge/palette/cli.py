"""sf palette …"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Optional

import typer

palette_app = typer.Typer(help="Colour palette research: pick colours that fit the site's tone.", no_args_is_help=True)


@palette_app.command("run")
def run_cmd(
    brief: Annotated[Path, typer.Argument(help="brief.json")],
    out: Annotated[Optional[Path], typer.Option(help="Plan folder (default projects/<name>/plan)")] = None,
    fetch: Annotated[bool, typer.Option("--fetch/--no-fetch", help="Read Design Seeds (else cached palettes only)")] = True,
    image: Annotated[Optional[list[Path]], typer.Option(help="Your own palette images, e.g. pins saved from Pinterest (repeatable)")] = None,
    pick: Annotated[Optional[str], typer.Option(help="Use this palette id instead of the top-scoring one")] = None,
    top: Annotated[int, typer.Option(help="How many options to preview")] = 4,
) -> None:
    """Research palettes, score them against the brief's tone, write palette.json/.md and previews."""
    from section_forge.palette.pipeline import run

    try:
        doc = run(brief, out, fetch=fetch, images=[str(i) for i in image or []], pick=pick, top=top, log=typer.echo)
    except KeyError as e:
        typer.echo(f"pick rejected: {e}")
        raise typer.Exit(2)
    c = doc["chosen"]
    typer.echo(f"chosen {c['id']} ({c['source']['title']}, {c['source']['source']}) score {c['score']} "
               f"{'passes' if c['passes'] else 'FAILS'} contrast checks")
    for k, v in c["roles"].items():
        typer.echo(f"  {k:14} {v}")


@palette_app.command("validate")
def validate_cmd(path: Annotated[Path, typer.Argument(help="palette.json")]) -> None:
    from section_forge.research.brief import validate

    errors = validate(json.loads(path.read_text(encoding="utf-8")), "palette.schema.json")
    for e in errors:
        typer.echo(f"  {e}")
    typer.echo("valid" if not errors else f"{len(errors)} error(s)")
    raise typer.Exit(1 if errors else 0)


@palette_app.command("tokens")
def tokens_cmd(path: Annotated[Path, typer.Argument(help="palette.json")]) -> None:
    """Print the chosen roles as CSS custom properties."""
    from section_forge.palette.pipeline import tokens_css

    typer.echo(tokens_css(json.loads(path.read_text(encoding="utf-8"))), nl=False)


@palette_app.command("record")
def record_cmd(path: Annotated[Path, typer.Argument(help="palette.json of a shipped site")]) -> None:
    """Remember which palette a project shipped, so the next projects don't reuse it."""
    from section_forge.palette.pipeline import record_use

    doc = json.loads(path.read_text(encoding="utf-8"))
    record_use(doc["project"], doc["chosen"]["id"])
    typer.echo(f"recorded {doc['chosen']['id']} for {doc['project']}")
