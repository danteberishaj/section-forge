"""Library first, crawl only for gaps.

For every slot: search the library. Slots with fewer than `min_candidates` eligible (or only stale) candidates are
gaps. While there are gaps and crawl budget left, crawl a small batch of templates nobody has captured yet (the brief's
Framer category first, then Trending, then Best), ingest it, and search again.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

from PIL import Image, ImageDraw, ImageFont

from section_forge.library.db import Library, data_dir
from section_forge.library.ingest import ingest_crawl
from section_forge.library.search import search_sections

from .brief import Slot

# crawl_fn(lists, category, max_templates, skip) -> run dir (or None when nothing was crawled)
CrawlFn = Callable[[tuple[str, ...], str | None, int, set[str]], "str | Path | None"]


def default_crawl(lists, category, max_templates, skip, log=print) -> Path | None:
    from section_forge.capture.crawl import CrawlOptions, crawl

    index = crawl(data_dir() / "crawls", CrawlOptions(lists=tuple(lists), category=category, max_templates=max_templates, skip=set(skip)), log=log)
    return Path(index["dir"]) if index["templates"] else None


def known_templates(lib: Library) -> set[str]:
    return {r[0] for r in lib.db.execute("SELECT template FROM source_site WHERE template IS NOT NULL")}


def _search_all(lib, slots: list[Slot], project_id, mood, avoid, k, min_candidates) -> dict:
    out = {}
    for s in slots:
        if s.search in out:
            continue
        r = search_sections(lib, s.search, content_shape=s.content_shape or None, mood=mood, avoid=avoid,
                            project_id=project_id, plan_size=len(slots), k=k)
        fresh = [c for c in r["candidates"] if not c["stale"]]
        r["gap"] = r["eligible"] < min_candidates or len(fresh) < min(min_candidates, max(1, r["eligible"]))
        out[s.search] = r
    return out


def gather(lib: Library, slots: list[Slot], *, project_id: str, mood: list[str], avoid: list[str],
           framer_category: str | None, crawl: CrawlFn | None = None, budget: int = 6, batch: int = 2,
           min_candidates: int = 6, k: int = 8, log=print) -> dict:
    """Candidates per slot after filling gaps. `crawl=None` searches only (no network)."""
    results = _search_all(lib, slots, project_id, mood, avoid, k, min_candidates)
    gaps_before = sorted(q for q, r in results.items() if r["gap"])
    rounds, crawled = [], 0
    feeds = ([("category", framer_category)] if framer_category else []) + [("trending", None), ("best", None)]
    feed_i = 0
    while crawl and budget - crawled > 0 and feed_i < len(feeds):
        gaps = [q for q, r in results.items() if r["gap"]]
        if not gaps:
            break
        name, cat = feeds[feed_i]
        n = min(batch, budget - crawled)
        skip = known_templates(lib)
        log(f"gaps: {', '.join(gaps)} → crawl {n} from {name}{' ' + cat if cat else ''} (skipping {len(skip)} known)")
        run = crawl((name if name != "category" else "trending",), cat, n, skip)
        added = {"sources": [], "sections": []}
        if run:
            added = ingest_crawl(lib, run)
        rounds.append({"feed": name, "category": cat, "run": str(run) if run else None, "templates": len(added["sources"]),
                       "sections": len(added["sections"]), "gaps": gaps})
        crawled += max(1, len(added["sources"]))
        if not added["sources"]:
            feed_i += 1  # this feed has nothing new left
            continue
        results = _search_all(lib, slots, project_id, mood, avoid, k, min_candidates)
    gaps_after = sorted(q for q, r in results.items() if r["gap"])
    return {"slots": results, "gaps_before": gaps_before, "gaps_after": gaps_after, "crawl_rounds": rounds,
            "crawled_templates": sum(r["templates"] for r in rounds)}


# ---------- contact sheets ----------

def _font(size: int):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


def contact_sheet(candidates: list[dict], out: Path, title: str, thumb_w: int = 420, max_h: int = 520, cols: int = 4) -> Path | None:
    """One image per slot: each candidate's screenshot (top part), numbered, with id, source and score."""
    cands = [c for c in candidates if c.get("screenshot") and Path(c["screenshot"]).exists()]
    if not cands:
        return None
    tiles = []
    for i, c in enumerate(cands, 1):
        im = Image.open(c["screenshot"]).convert("RGB")
        h = round(im.height * thumb_w / im.width)
        im = im.resize((thumb_w, h), Image.LANCZOS).crop((0, 0, thumb_w, min(h, max_h)))
        tile = Image.new("RGB", (thumb_w, max_h + 54), "#f2f2f2")
        tile.paste(im, (0, 0))
        d = ImageDraw.Draw(tile)
        d.rectangle((0, max_h, thumb_w, max_h + 54), fill="#111")
        d.text((8, max_h + 6), f"{i}. {c['section_id']}  score {c['score']:+.2f}", fill="#fff", font=_font(15))
        d.text((8, max_h + 28), f"{(c['source'].get('template') or '')[:30]}  ·  {c['archetype']}  ·  {' '.join(c['tags'][:3])}",
               fill="#bbb", font=_font(13))
        tiles.append(tile)
    rows = (len(tiles) + cols - 1) // cols
    gap = 12
    sheet = Image.new("RGB", (cols * thumb_w + (cols + 1) * gap, 44 + rows * (max_h + 54 + gap) + gap), "#fff")
    ImageDraw.Draw(sheet).text((gap, 12), title, fill="#111", font=_font(20))
    for i, t in enumerate(tiles):
        r, col = divmod(i, cols)
        sheet.paste(t, (gap + col * (thumb_w + gap), 44 + gap + r * (max_h + 54 + gap)))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=82)
    return out


def write_candidates(plan_dir: Path, slots: list[Slot], gathered: dict) -> Path:
    """plan/candidates.json + plan/candidates/<nn>-<slot>.jpg for the agent to look at before scoring."""
    plan_dir.mkdir(parents=True, exist_ok=True)
    doc = {"gaps_before": gathered["gaps_before"], "gaps_after": gathered["gaps_after"], "crawl_rounds": gathered["crawl_rounds"], "slots": []}
    for s in slots:
        r = gathered["slots"][s.search]
        sheet = contact_sheet(r["candidates"], plan_dir / "candidates" / f"{s.position:02d}-{s.slot}.jpg",
                              f"{s.page} · {s.position:02d} {s.slot} ({s.search}) · {s.question}")
        doc["slots"].append({"page": s.page, "slot": s.slot, "search": s.search, "position": s.position,
                             "content_shape": s.content_shape, "eligible": r["eligible"], "gap": r["gap"],
                             "contact_sheet": str(sheet.relative_to(plan_dir)) if sheet else None,
                             "candidates": [{k: c[k] for k in ("section_id", "score", "components", "archetype", "tags", "depth", "stale", "screenshot")}
                                            | {"source": c["source"].get("template")} for c in r["candidates"]]})
    f = plan_dir / "candidates.json"
    f.write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    return f
