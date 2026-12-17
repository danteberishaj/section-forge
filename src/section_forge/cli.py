"""`sf` command line."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Annotated, Optional

import typer

from section_forge.image_audit import files as image_files

# Windows consoles default to a legacy code page that can't print ✅/❌.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure") and (_stream.encoding or "").lower() not in ("utf-8", "utf8"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

app = typer.Typer(help="Section Forge tools.", no_args_is_help=True)
image_app = typer.Typer(help="Check images (files and rendered pages).", no_args_is_help=True)
app.add_typer(image_app, name="image-audit")

ICON = {"pass": "✅", "info": "ℹ️ ", "warn": "⚠️ ", "fail": "❌"}


def _register_capture() -> None:
    try:
        from section_forge.capture.cli import capture_app
    except ImportError:  # capture not built yet
        return
    app.add_typer(capture_app, name="capture")


def _register_library() -> None:
    from section_forge.library.cli import library_app

    app.add_typer(library_app, name="library")


def _register_research() -> None:
    from section_forge.research.cli import research_app

    app.add_typer(research_app, name="research")


_register_capture()
_register_library()
_register_research()


@image_app.command("files")
def image_files_cmd(
    paths: Annotated[Optional[list[Path]], typer.Argument(help="Image files or folders")] = None,
    manifest: Annotated[Optional[Path], typer.Option(help="Image manifest JSON (schemas/image-manifest.schema.json)")] = None,
    min_width: Annotated[Optional[int], typer.Option(help="Minimum source width (largest rendered CSS width × 2)")] = None,
    aspect: Annotated[Optional[str], typer.Option(help="Slot aspect ratio, e.g. 16:9")] = None,
    role: Annotated[Optional[str], typer.Option(help="hero, content, product, mood, logo, icon, …")] = None,
    palette: Annotated[Optional[str], typer.Option(help='Brand colours, e.g. "#0b0b0f,#ff5a1f"')] = None,
    stage: Annotated[str, typer.Option(help="source or export (export enforces weight and format)")] = "source",
    as_json: Annotated[bool, typer.Option("--json", help="Print a JSON report")] = False,
) -> None:
    """Check image files against the slots they will fill."""
    pal = [p.strip() for p in palette.split(",")] if palette else None
    results = image_files.audit_manifest(manifest, pal) if manifest else []
    for f in image_files.collect(paths or []):
        results.append(image_files.audit_image(f, role=role, min_width=min_width, aspect=aspect, palette=pal, stage=stage))
    if not results:
        typer.echo("No images found.", err=True)
        raise typer.Exit(2)
    summary = image_files.summarise(results)
    if as_json:
        typer.echo(json.dumps({"summary": summary, "results": [r.to_dict() for r in results]}, indent=2, ensure_ascii=False))
    else:
        for r in results:
            slot = f"  → {r.slot}" if r.slot else ""
            typer.echo(f"\n{ICON[r.status]} {r.file}{slot}{f' ({r.role})' if r.role else ''}")
            if r.width:
                dom = f", dominant {' '.join(d['hex'] for d in (r.dominant or [])[:3])}" if r.dominant else ""
                typer.echo(f"   {r.width}×{r.height} {r.format}, {r.bytes / 1024:.0f} KB{dom}")
            for c in r.checks:
                if c.status != "pass":
                    typer.echo(f"   {ICON[c.status]} {c.id}: {c.message}")
        typer.echo("\nSummary: " + ", ".join(f"{v} {k}" for k, v in summary.items()))
    raise typer.Exit(1 if any(r.status == "fail" for r in results) else 0)


@image_app.command("export")
def image_export_cmd(
    manifest: Annotated[Path, typer.Argument(help="Image manifest with approved files, rights and alt text")],
    out: Annotated[Path, typer.Argument(help="Output folder, e.g. projects/<name>/app/public/images")],
) -> None:
    """Pre-build: export AVIF + WebP at standard widths (no upscaling, sRGB, metadata stripped) and images.json."""
    from section_forge.image_audit.export import export_manifest

    try:
        index = export_manifest(manifest, out)
    except ValueError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(2)
    for stem, v in index.items():
        drop = f"  (dropped {', '.join(map(str, v['dropped']))}: over budget at the quality floor)" if v["dropped"] else ""
        typer.echo(f"  {stem}: {v['width']}×{v['height']} → {', '.join(map(str, v['widths']))}{drop}")
    typer.echo(f"wrote {out / 'images.json'} and {manifest.parent / 'image-manifest.export.json'}")
    typer.echo(f"next: sf image-audit files --manifest {manifest.parent / 'image-manifest.export.json'}")


@image_app.command("rendered")
def image_rendered_cmd(
    url: Annotated[str, typer.Argument(help="Page URL, e.g. http://localhost:3000/")],
    widths: Annotated[str, typer.Option(help="Viewport widths")] = "390,768,1024,1440",
    dpr: Annotated[float, typer.Option(help="Device pixel ratio")] = 2,
    as_json: Annotated[bool, typer.Option("--json", help="Print a JSON report")] = False,
) -> None:
    """Check the images of a built page in Chromium at several widths."""
    from section_forge.image_audit.rendered import audit_url

    reports = audit_url(url, [int(w) for w in widths.split(",")], dpr)
    if as_json:
        typer.echo(json.dumps(reports, indent=2, ensure_ascii=False))
    else:
        for rep in reports:
            vp = rep["viewport"]
            typer.echo(f"\n== {vp['width']}×{vp['height']} @{vp['dpr']}x  LCP: {rep['lcp']}  {rep['summary']}")
            for f in rep["findings"]:
                typer.echo(f"   {ICON.get(f['status'], '•')} {f['check']} {f['element']}: {f['message']}")
    raise typer.Exit(1 if any(f["status"] == "fail" for rep in reports for f in rep["findings"]) else 0)


if __name__ == "__main__":
    app()


def _register_palette() -> None:
    from section_forge.palette.cli import palette_app

    app.add_typer(palette_app, name="palette")


_register_palette()


def _register_spec() -> None:
    from section_forge.spec.cli import spec_app

    app.add_typer(spec_app, name="spec")


def _register_build() -> None:
    from section_forge.build.cli import build_app

    app.add_typer(build_app, name="build")


_register_spec()
_register_build()
