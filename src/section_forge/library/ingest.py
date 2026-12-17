"""Put crawl results and deep captures into the library (idempotent upserts; never downgrades depth)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from urllib.parse import urlparse

from section_forge.library import features as F
from section_forge.library import expressive as X
from section_forge.library.db import Library, now, short_id

DEPTH_ORDER = {"shallow": 0, "captured": 1, "verified": 2}


def norm_url(url: str) -> str:
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}{p.path.rstrip('/') or '/'}"


def source_id(url: str, slug: str | None = None) -> str:
    """One source = one template: its preview URL plus marketplace slug when known."""
    return short_id(norm_url(url), slug or "")


def section_id(page_url: str, selector: str) -> str:
    return short_id(norm_url(page_url), selector)


def _merge_tags(old: dict | None, auto: list[str]) -> dict:
    old = old if isinstance(old, dict) else {}
    return {"auto": sorted(set(auto)), "agent": old.get("agent", [])}


def upsert_source(lib: Library, preview_url: str, entry: dict) -> str:
    sid = source_id(preview_url, entry.get("slug"))
    existing = lib.source(sid)
    lists = (existing or {}).get("lists") or {}
    lists.update(entry.get("ranks") or ({entry["list"]: None} if entry.get("list") else {}))
    lib.db.execute(
        """INSERT INTO source_site (id, url, template, template_url, name, creator, category, price, lists, captured_at)
           VALUES (?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(id) DO UPDATE SET template=COALESCE(excluded.template, template),
             template_url=COALESCE(excluded.template_url, template_url), name=COALESCE(excluded.name, name),
             creator=COALESCE(excluded.creator, creator), category=COALESCE(excluded.category, category),
             price=COALESCE(excluded.price, price), lists=excluded.lists, captured_at=excluded.captured_at""",
        (sid, norm_url(preview_url), entry.get("slug"), entry.get("template_url"), entry.get("name"),
         entry.get("creator"), entry.get("category"), entry.get("price"), json.dumps(lists), now()))
    return sid


def _upsert_section(lib: Library, row: dict, visual_png: Path | None) -> str:
    sec_id = section_id(row["page_url"], row["selector"])
    old = lib.section(sec_id)
    depth = row.get("capture_depth", "shallow")
    if old and DEPTH_ORDER[old["capture_depth"]] > DEPTH_ORDER[depth]:
        depth = old["capture_depth"]
    outline = row.get("outline") or (old or {}).get("outline") or {}
    box = {"w": row.get("width") or (old or {}).get("width") or 1440, "h": row.get("height") or (old or {}).get("height") or 600}

    auto_tags = F.media_tags(outline) + row.get("extra_tags", [])
    pending: dict = {}
    shot_rel = (old or {}).get("screenshot")
    if visual_png and visual_png.exists():
        dest = lib.root / "sections" / sec_id / ("shallow.png" if depth == "shallow" or not shot_rel else visual_png.name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if visual_png.resolve() != dest.resolve():
            shutil.copyfile(visual_png, dest)
        if not shot_rel or row.get("replace_screenshot", True):
            shot_rel = lib.rel(dest)
    if shot_rel:
        vis = F.visual_features(lib.abs(shot_rel))
        pending["visual"] = vis
        pending["expressive"] = X.raw_features(lib.abs(shot_rel))
        auto_tags += F.visual_tags(vis)
    if outline:
        pending["structure"] = F.structure_vector(outline, box)
        pending["content"] = F.content_vector(F.content_shape(outline))
    tags = _merge_tags((old or {}).get("tags"), auto_tags + [t for t in ((old or {}).get("tags") or {}).get("auto", []) if t.startswith("motion:") or t == "display-type"])

    lib.db.execute(
        """INSERT INTO section (id, source_site_id, page_url, selector, position, archetype, archetype_by, name, heading,
             width, height, outline, tags, capture_depth, screenshot, capture_path, spec_path, content_hash, captured_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(id) DO UPDATE SET position=COALESCE(excluded.position, position),
             archetype=CASE WHEN archetype_by='manual' THEN archetype ELSE excluded.archetype END,
             archetype_by=CASE WHEN archetype_by='manual' THEN archetype_by ELSE excluded.archetype_by END,
             name=COALESCE(excluded.name, name), heading=COALESCE(excluded.heading, heading),
             width=excluded.width, height=excluded.height, outline=excluded.outline, tags=excluded.tags,
             capture_depth=excluded.capture_depth, screenshot=excluded.screenshot,
             capture_path=COALESCE(excluded.capture_path, capture_path), spec_path=COALESCE(excluded.spec_path, spec_path),
             content_hash=COALESCE(excluded.content_hash, content_hash), captured_at=excluded.captured_at""",
        (sec_id, row["source_site_id"], norm_url(row["page_url"]), row["selector"], row.get("position"),
         (old or {}).get("archetype") if (old or {}).get("archetype_by") == "manual" else row.get("archetype", "unknown"),
         row.get("archetype_by"), row.get("name"), row.get("heading"), box["w"], box["h"], json.dumps(outline),
         json.dumps(tags), depth, shot_rel, row.get("capture_path"), row.get("spec_path"), row.get("content_hash"), now()))
    for kind, vec in pending.items():
        lib.put_vector(sec_id, kind, vec)
    return sec_id


def ingest_crawl(lib: Library, run_dir: str | Path) -> dict:
    """Add every captured template of a crawl run (index.json + <slug>/sections.json + screenshots)."""
    run_dir = Path(run_dir)
    index = json.loads((run_dir / "index.json").read_text(encoding="utf-8"))
    added, sources = [], []
    for entry in index["templates"]:
        if not entry.get("sections") or not entry.get("preview_url"):
            continue
        sid = upsert_source(lib, entry["preview_url"], entry)
        sources.append(sid)
        added += _ingest_page(lib, sid, entry["preview_url"], run_dir / entry["slug"])
    lib.db.commit()
    return {"sources": sources, "sections": added}


def ingest_segments(lib: Library, seg_dir: str | Path, page_url: str, meta: dict | None = None) -> dict:
    """Add the output of `sf capture segment` (one page)."""
    sid = upsert_source(lib, page_url, meta or {})
    added = _ingest_page(lib, sid, page_url, Path(seg_dir))
    lib.db.commit()
    return {"sources": [sid], "sections": added}


def _ingest_page(lib: Library, sid: str, page_url: str, seg_dir: Path) -> list[str]:
    """Upsert one segmented page. A re-segmentation replaces the page's old shallow, never-used sections."""
    page = json.loads((seg_dir / "sections.json").read_text(encoding="utf-8"))
    added = []
    for s in page["sections"]:
        added.append(_upsert_section(lib, {
            "source_site_id": sid, "page_url": page_url, "selector": s["selector"], "position": s["index"],
            "archetype": s["archetype"], "archetype_by": s.get("archetype_by"), "name": s.get("name"),
            "heading": s["outline"].get("heading"), "width": s["box"]["w"], "height": s["box"]["h"],
            "outline": s["outline"], "capture_depth": "shallow",
        }, seg_dir / s["screenshot"] if s.get("screenshot") else None))
    stale = [r["id"] for r in lib.db.execute(
        f"""SELECT id FROM section WHERE page_url = ? AND capture_depth = 'shallow' AND rubric_score IS NULL
            AND id NOT IN ({','.join('?' * len(added)) or "''"}) AND id NOT IN (SELECT section_id FROM usage)""",
        [norm_url(page_url), *added]).fetchall()]
    for sec in stale:
        lib.db.execute("DELETE FROM section_vector WHERE section_id = ?", (sec,))
        lib.db.execute("DELETE FROM section WHERE id = ?", (sec,))
        shutil.rmtree(lib.root / "sections" / sec, ignore_errors=True)
    return added


def _walk(n):
    yield n
    for c in n.get("children", []):
        yield from _walk(c)


def outline_from_tree(tree: dict) -> dict:
    nodes = list(_walk(tree))
    text = " ".join(n.get("text", "") for n in nodes)
    heads = [{"level": n["level"], "text": n.get("text", "")[:80]} for n in nodes if n.get("level")]
    media = [n.get("media", {}).get("kind") for n in nodes if n.get("media")]
    return {"heading": heads[0]["text"] if heads else None, "headings": heads, "h1": sum(1 for h in heads if h["level"] == 1),
            "images": sum(1 for m in media if m in ("img", "background")), "videos": media.count("video"), "svgs": media.count("svg"),
            "buttons": sum(1 for n in nodes if n["tag"] == "button" or n.get("role") == "button"),
            "links": sum(1 for n in nodes if n["tag"] == "a"), "inputs": sum(1 for n in nodes if n["tag"] in ("input", "textarea", "select")),
            "lists": sum(1 for n in nodes if n["tag"] in ("ul", "ol")), "words": len(text.split()),
            "has_price": any(c in text for c in "$€£") , "has_quote": any(n["tag"] == "blockquote" for n in nodes), "has_details": False}


def capture_tags(data: dict) -> list[str]:
    m = data.get("motion", {})
    n = len(m.get("entrance", [])) + len(m.get("scroll", [])) + len([a for a in m.get("animations", []) if a["timing"].get("iterations") != "infinite"])
    loops = len([a for a in m.get("animations", []) if a["timing"].get("iterations") == "infinite"])
    tags = ["motion:none" if n == 0 and loops == 0 else "motion:subtle" if n <= 6 else "motion:rich"]
    if m.get("scroll"):
        tags.append("motion:scroll-linked")
    if loops:
        tags.append("motion:loop")
    first = next(iter(data["breakpoints"].values()), None)
    if first:
        styles = first["tokens"]["type_styles"]
        sizes = [float(s["size"].rstrip("px")) for s in styles if s.get("size", "").endswith("px")]
        if sizes:
            body = max(styles, key=lambda s: s["count"])["size"]
            if max(sizes) / float(body.rstrip("px")) >= 3:
                tags.append("display-type")
    return tags


def ingest_capture(lib: Library, capture_dir: str | Path, archetype: str | None = None, section_id_: str | None = None) -> str:
    """Add or upgrade a section from `sf capture section` output (depth → captured).

    section_id_: the library row this capture belongs to (the page may have redirected, changing the URL-derived id)."""
    capture_dir = Path(capture_dir)
    data = json.loads((capture_dir / "capture.json").read_text(encoding="utf-8"))
    meta = data["meta"]
    sec_id = section_id_ or section_id(meta["url"], meta["selector"])
    old = lib.section(sec_id)
    sid = old["source_site_id"] if old else upsert_source(lib, meta["url"], {"name": meta.get("title")})
    bps = data["breakpoints"]
    widest = max(bps, key=int)
    tree = bps[widest]["tree"]
    outline = (old or {}).get("outline") or outline_from_tree(tree)
    _upsert_section(lib, {
        "source_site_id": sid, "page_url": (old or {}).get("page_url") or meta["url"], "selector": meta["selector"], "position": (old or {}).get("position"),
        "archetype": archetype or (old or {}).get("archetype") or "unknown",
        "archetype_by": "manual" if archetype else (old or {}).get("archetype_by"),
        "name": (old or {}).get("name"), "heading": outline.get("heading"),
        "width": tree["box"]["w"], "height": tree["box"]["h"], "outline": outline,
        "capture_depth": "captured", "capture_path": lib.rel(capture_dir), "content_hash": meta.get("content_hash"),
        "extra_tags": capture_tags(data), "replace_screenshot": not old,
    }, capture_dir / bps[widest]["screenshot"])
    lib.db.commit()
    return sec_id


def mark_verified(lib: Library, section_id_: str, report_path: str | Path, spec_path: str | Path | None = None) -> bool:
    report = json.loads(Path(report_path).read_text(encoding="utf-8"))
    if not report.get("passed"):
        return False
    lib.db.execute("UPDATE section SET capture_depth='verified', verified_at=?, spec_path=COALESCE(?, spec_path) WHERE id=?",
                   (now(), lib.rel(spec_path) if spec_path else None, section_id_))
    lib.db.commit()
    return True


def rate_section(lib: Library, section_id_: str, score: float | None = None, notes: str | None = None,
                 tags: list[str] | None = None, archetype: str | None = None) -> dict:
    """Store the design-research rubric result (cached so the next build doesn't re-score)."""
    s = lib.section(section_id_)
    if not s:
        raise KeyError(section_id_)
    t = s["tags"] if isinstance(s["tags"], dict) else {"auto": [], "agent": []}
    if tags is not None:
        t["agent"] = sorted(set(tags))
    lib.db.execute("""UPDATE section SET rubric_score=COALESCE(?, rubric_score), rubric_notes=COALESCE(?, rubric_notes), tags=?,
                      archetype=COALESCE(?, archetype), archetype_by=CASE WHEN ? IS NULL THEN archetype_by ELSE 'manual' END
                      WHERE id=?""", (score, notes, json.dumps(t), archetype, archetype, section_id_))
    lib.db.commit()
    return lib.section(section_id_)
