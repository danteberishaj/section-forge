"""Project scaffold: copy templates/app into projects/<name>/app, write the brief's content as data, run tokens."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from section_forge.research.brief import validate

from . import tokens

REPO = Path(__file__).resolve().parents[3]
TEMPLATE = REPO / "templates" / "app"
NPM = "npm.cmd" if shutil.which("npm.cmd") else "npm"


def site_content(brief: dict) -> dict:
    """Everything a component may print comes from here: the brief's own words, never source copy."""
    p = brief["product"]
    return {
        "meta": {"title": f"{p['name']}: {p['one_liner'].split(':')[0].rstrip('.')}",
                 "description": p["one_liner"], "lang": brief.get("lang", "en"),
                 "themeColor": (brief.get("brand", {}).get("colors") or ["#ffffff"])[1 if len(brief.get("brand", {}).get("colors") or []) > 1 else 0]},
        "goal": brief["goal"], "audience": brief["audience"], "tone": brief.get("tone"),
        "pages": brief["pages"], "product": p,
    }


def init(project_dir: Path, *, install: bool = True, force: bool = False, log=print) -> Path:
    brief_path = project_dir / "brief.json"
    brief = json.loads(brief_path.read_text(encoding="utf-8"))
    errs = validate(brief, "content-brief.schema.json")
    if errs:
        raise ValueError(f"brief does not validate: {errs[:3]}")
    app = project_dir / "app"
    if app.exists() and not force:
        log(f"  {app} exists: keeping it (use --force to re-copy the template)")
    else:
        shutil.copytree(TEMPLATE, app, dirs_exist_ok=True, ignore=shutil.ignore_patterns("node_modules", ".next", "out", "README.md"))
        log(f"  copied template → {app}")
    (app / "src" / "content" / "site.json").write_text(json.dumps(site_content(brief), indent=1, ensure_ascii=False), encoding="utf-8")
    system = tokens.write(project_dir)
    log(f"  design system: {system['fonts']['display']['family']} / {system['fonts']['body']['family']}, "
        f"ratio {system['type']['ratio']}, radius {system['radius']['card_px']}px, container {system['space']['container_px']}px")
    if install and not (app / "node_modules").exists():
        log("  npm install …")
        subprocess.run([NPM, "install", "--no-audit", "--no-fund", "--loglevel=error"], cwd=app, check=True)
    return app


def build(app: Path, log=print) -> Path:
    """`next build` (static export) → app/out."""
    r = subprocess.run([NPM, "run", "build"], cwd=app, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        tail = "\n".join((r.stdout + r.stderr).strip().splitlines()[-40:])
        raise RuntimeError(f"next build failed:\n{tail}")
    log("  next build: ok")
    return app / "out"
