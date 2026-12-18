"""sf palette run: tone profile → researched palettes → scored → colour roles that pass contrast → palette.json + preview."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from PIL import Image, ImageDraw, ImageFont

from section_forge.library.db import Library, data_dir
from section_forge.research import brief as B

from . import sources
from .score import build_roles, check_roles, describe, score_palette
from .tone import tone_profile

RECENT = 5


def _used_path() -> Path:
    return data_dir() / "palettes" / "used.json"


def recent_palettes(project: str, k: int = RECENT, verdicts: list[dict] | None = None) -> set[str]:
    """Palettes the next site should not reuse: the last k other projects' palettes, plus every palette of a build the
    user rated rejected or fine (docs/design-verdicts.json), the project's own included, so a redesign after a rejected
    build doesn't get the rejected palette back (snaxx-tech, 2026-12-18)."""
    from section_forge import verdicts as V

    p = _used_path()
    used = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    poor = {v["build"] for v in (V.load() if verdicts is None else verdicts) if v.get("verdict") in ("rejected", "fine")}
    return ({u["palette"] for u in [u for u in used if u["project"] != project][-k:]}
            | {u["palette"] for u in used if u["project"] in poor})


def record_use(project: str, palette_id: str) -> None:
    p = _used_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    used = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    used = [u for u in used if u["project"] != project] + [{"project": project, "palette": palette_id}]
    p.write_text(json.dumps(used, indent=1), encoding="utf-8")


def _font(size: int):
    for name in ("arial.ttf", "DejaVuSans.ttf", "Helvetica.ttc"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def preview(option: dict, path: Path) -> Path:
    """A mini page in the roles: hero, card, button, link, inverted band, plus the source palette strip."""
    r = option["roles"]
    W, H = 900, 560
    im = Image.new("RGB", (W, H), r["bg"])
    d = ImageDraw.Draw(im)
    d.text((40, 36), option["source"]["title"][:40] + f"  ·  score {option['score']}", fill=r["text-muted"], font=_font(15))
    d.text((40, 70), "Headline in the text colour", fill=r["text"], font=_font(34))
    d.text((40, 118), "Secondary copy in the muted colour, for longer sentences.", fill=r["text-muted"], font=_font(18))
    d.rounded_rectangle((40, 160, 210, 206), 8, fill=r["accent-button"])
    d.text((62, 172), "Start free", fill=r["on-accent"], font=_font(18))
    d.text((232, 172), "A text link →", fill=r["accent-text"], font=_font(18))
    d.rounded_rectangle((40, 232, 430, 352), 14, fill=r["surface"], outline=r["border"])
    d.text((62, 252), "Card on the surface colour", fill=r["text"], font=_font(20))
    d.text((62, 284), "Muted line inside a card.", fill=r["text-muted"], font=_font(16))
    if "accent-2" in r:
        d.rounded_rectangle((62, 314, 150, 336), 11, fill=r["accent-2"])
    d.rectangle((460, 232, 860, 352), fill=r["inverse-bg"])
    d.text((480, 252), "Inverted band", fill=r["inverse-text"], font=_font(20))
    d.rectangle((480, 300, 560, 306), fill=r["accent"])
    # roles strip
    keys = [k for k in ("bg", "surface", "border", "text", "text-muted", "accent", "accent-2") if k in r]
    w = (W - 80) // len(keys)
    for i, k in enumerate(keys):
        d.rectangle((40 + i * w, 384, 40 + (i + 1) * w - 6, 444), fill=r[k], outline=r["border"])
        d.text((40 + i * w, 450), f"{k}\n{r[k]}", fill=r["text-muted"], font=_font(12))
    # source strip
    cols = option["source"]["colors"]
    w2 = (W - 80) // max(1, len(cols))
    for i, c in enumerate(cols):
        d.rectangle((40 + i * w2, 500, 40 + (i + 1) * w2, 540), fill=c)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path)
    return path


def run(brief_path: str | Path, out: str | Path | None = None, fetch: bool = True, images: list[str] | None = None,
        pick: str | None = None, top: int = 4, fetcher: sources.Fetch | None = None,
        log: Callable[[str], None] = print) -> dict:
    brief = B.load_brief(brief_path)
    from section_forge.research.pipeline import plan_dir_for
    plan_dir = plan_dir_for(brief, Path(brief_path), out)
    plan_dir.mkdir(parents=True, exist_ok=True)
    direction = B.load_direction(plan_dir)
    profile = tone_profile(brief, direction)
    log(f"tone: {profile.surface} surface, {profile.chroma} accents, warmth {profile.warmth}, anchors {profile.anchors}")

    cands: list[dict] = []
    labels = sources.seed_labels(profile)
    if fetch:
        cands += sources.design_seeds(labels, fetch=fetcher, log=log)
    else:
        cache = sources.load_cache()
        cands += [p for p in cache.values() if set(p["tags"]) & set(labels)]
    with Library() as lib:
        cands += sources.from_library(lib)
    cands += sources.from_images(images or [])
    if not cands:
        raise RuntimeError("No palettes to choose from: allow fetching, crawl some templates, or pass --image files.")

    used = recent_palettes(brief["project"])
    # Templates this site borrows sections from: their colours would undo the re-skin.
    plan_file = plan_dir / "section-plan.json"
    borrowed = set()
    if plan_file.exists():
        plan = json.loads(plan_file.read_text(encoding="utf-8"))
        borrowed = {s.get("source_template") for pg in plan.get("pages", []) for s in pg.get("sections", [])} - {None}
    scored = []
    for c in cands:
        s = score_palette(c, profile, used)
        if c["source"] == "library" and c["title"] in borrowed:
            s["score"] = max(0.0, s["score"] - 25)
            s["why"].append("a template this site borrows sections from (−25): its colours would undo the re-skin")
        if c["source"] == "user":
            s["score"] = min(100.0, s["score"] + 10)   # the user's own taste counts
            s["why"].append("supplied by the user (+10)")
        scored.append({**s, "source": c})
    scored.sort(key=lambda x: -x["score"])

    options = []
    for s in scored[:top]:
        roles = build_roles(s["source"], profile)
        checks = check_roles(roles, profile.text_contrast)
        options.append({"id": s["source"]["id"], "score": s["score"], "why": s["why"], "source": s["source"],
                        "roles": roles, "checks": checks, "character": describe(roles),
                        "passes": all(c["pass"] for c in checks)})
    if pick:
        chosen = next((o for o in options if o["id"] == pick), None)
        if chosen is None:
            src = next((c for c in cands if c["id"] == pick), None)
            if src is None:
                raise KeyError(f"No palette {pick!r} among the candidates")
            roles = build_roles(src, profile)
            chosen = {"id": pick, "score": score_palette(src, profile, used)["score"], "why": ["picked"], "source": src,
                      "roles": roles, "checks": check_roles(roles, profile.text_contrast), "character": describe(roles)}
            chosen["passes"] = all(c["pass"] for c in chosen["checks"])
        picked_by = "agent"
    else:
        chosen = next((o for o in options if o["passes"]), options[0])
        picked_by = "auto"

    for i, o in enumerate(options):
        o["preview"] = preview(o, plan_dir / "palette" / f"option-{i + 1}.png").relative_to(plan_dir).as_posix()
    if "preview" not in chosen:
        chosen["preview"] = preview(chosen, plan_dir / "palette" / "chosen.png").relative_to(plan_dir).as_posix()

    doc = {
        "project": brief["project"], "status": "draft", "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "tone": profile.to_dict(), "picked_by": picked_by,
        "chosen": {k: chosen[k] for k in ("id", "score", "why", "roles", "checks", "character", "passes", "preview")} | {
            "source": {k: chosen["source"][k] for k in ("source", "title", "url", "colors", "tags")}},
        "rationale": "",
        "alternates": [{"id": o["id"], "score": o["score"], "preview": o["preview"], "passes": o["passes"],
                        "source": {k: o["source"][k] for k in ("source", "title", "url", "colors")}}
                       for o in options if o["id"] != chosen["id"]],
        "research": {"design_seeds_tags": labels, "candidates": len(cands),
                     "by_source": {s: sum(1 for c in cands if c["source"] == s) for s in ("design-seeds", "library", "user")},
                     "recent_excluded": sorted(used)},
    }
    errors = B.validate(doc, "palette.schema.json")
    if errors:
        raise ValueError("palette.json does not match schemas/palette.schema.json:\n  " + "\n  ".join(errors))
    (plan_dir / "palette.json").write_text(json.dumps(doc, indent=1), encoding="utf-8")
    (plan_dir / "palette.md").write_text(palette_md(doc), encoding="utf-8")
    return doc


def palette_md(doc: dict) -> str:
    c, t = doc["chosen"], doc["tone"]
    lines = [f"# Palette: {doc['project']}", "", f"**Status:** {doc['status']} · picked by {doc['picked_by']}", "",
             f"Tone: {t['surface']} surface, {t['chroma']} accents, warmth {t['warmth']}, {t['accents']} accent(s); "
             f"words {', '.join(t['words']) or '–'}; avoid {', '.join(t['avoid']) or '–'}; brand anchors {', '.join(t['anchors']) or '–'}", "",
             f"## Chosen: {c['source']['title']} ({c['source']['source']}) · score {c['score']}", "",
             f"![chosen]({c['preview']})", "", f"Source: {c['source']['url']} · {' '.join(c['source']['colors'])}", ""]
    if doc.get("rationale"):
        lines += [doc["rationale"], ""]
    lines += ["| role | colour |", "|---|---|"] + [f"| {k} | `{v}` |" for k, v in c["roles"].items()]
    lines += ["", "| pair | ratio | min | use |", "|---|---|---|---|"]
    lines += [f"| {x['fg']} on {x['bg']} | {x['ratio']} {'✓' if x['pass'] else '✗'} | {x['min']} | {x['use']} |" for x in c["checks"]]
    lines += ["", "Why: " + "; ".join(c["why"]), "", "## Alternates", ""]
    lines += [f"- `{a['id']}` {a['source']['title']} ({a['source']['source']}) · {a['score']}{'' if a['passes'] else ' · fails a check'} · ![]({a['preview']})" for a in doc["alternates"]]
    r = doc["research"]
    lines += ["", f"Research: {r['candidates']} palettes ({', '.join(f'{k} {v}' for k, v in r['by_source'].items())}); "
              f"Design Seeds tags {', '.join(r['design_seeds_tags'])}."]
    return "\n".join(lines) + "\n"


def tokens_css(doc: dict) -> str:
    """CSS custom properties for the build step (Tailwind reads them via theme.extend.colors)."""
    return ":root {\n" + "".join(f"  --color-{k}: {v};\n" for k, v in doc["chosen"]["roles"].items()) + "}\n"
