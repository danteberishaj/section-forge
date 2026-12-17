"""Candidate search with the anti-repetition rules from docs/RAG.md, plus coverage reporting."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone

from section_forge.library import expressive as X
from section_forge.library import features as F
from section_forge.library.db import Library

RECENT_PROJECTS = 5          # K: sections used in the last K projects are excluded
MAX_SOURCE_SHARE = 0.40      # one source site may provide at most 40% of a plan
USAGE_HALF_LIFE_DAYS = 30
STALE_DAYS = 90
ARCHETYPES = ["nav", "hero", "logos", "features", "services", "work", "about", "stats", "process", "testimonials",
              "pricing", "faq", "team", "blog", "integrations", "comparison", "contact", "cta", "footer"]


@dataclass
class Weights:
    fit: float = 0.35
    style: float = 0.20
    quality: float = 0.25
    use: float = 0.30
    source: float = 0.20
    mmr: float = 0.35
    expressive: float = 0.0   # set from the brief's boldness (BOLDNESS below)


# How much a bold-looking section is worth in search, per the brief's `creative.boldness` (docs/design-principles.md §15).
BOLDNESS = {"safe": 0.0, "bold": 0.30, "wild": 0.50}
DEFAULT_BOLDNESS = "bold"


def weights_for(boldness: str | None) -> Weights:
    return Weights(expressive=BOLDNESS.get(boldness or DEFAULT_BOLDNESS, BOLDNESS[DEFAULT_BOLDNESS]))


def _days_since(iso: str) -> float:
    t = datetime.fromisoformat(iso)
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - t).total_seconds() / 86400


def recent_projects(lib: Library, project_id: str | None, k: int = RECENT_PROJECTS) -> list[str]:
    rows = lib.db.execute("SELECT id FROM project WHERE id IS NOT ? ORDER BY created_at DESC, rowid DESC LIMIT ?", (project_id, k)).fetchall()
    return [r["id"] for r in rows]


def quality_of(section: dict, source: dict | None) -> tuple[float, str]:
    """Rubric score if the agent has scored it, else a prior from the marketplace list rank."""
    if section.get("rubric_score") is not None:
        return section["rubric_score"] / 100, "rubric"
    q = 0.55
    lists = (source or {}).get("lists") or {}
    if "best" in lists:
        q += 0.15 - 0.004 * min(25, lists["best"] or 25)
    if "trending" in lists:
        q += 0.08 - 0.003 * min(25, lists["trending"] or 25)
    if section["capture_depth"] == "verified":
        q += 0.05
    return min(1.0, q), "prior"


def _all_tags(section: dict) -> set[str]:
    t = section.get("tags") or {}
    return set(t.get("auto", [])) | set(t.get("agent", [])) if isinstance(t, dict) else set(t)


def section_similarity(lib_vecs: dict, a: str, b: str) -> float:
    vis, struct = lib_vecs["visual"], lib_vecs["structure"]
    parts, w = 0.0, 0.0
    if a in vis and b in vis:
        parts += 0.6 * F.visual_similarity(vis[a], vis[b]); w += 0.6
    if a in struct and b in struct:
        parts += 0.4 * F.structure_similarity(struct[a], struct[b]); w += 0.4
    return parts / w if w else 0.0


def search_sections(lib: Library, slot: str, *, content_shape: dict | None = None, mood: list[str] | None = None,
                    project_id: str | None = None, selected: list[str] | None = None, plan_size: int = 7,
                    category: str | None = None, k: int = 20, include_excluded: bool = False,
                    weights: Weights | None = None, avoid: list[str] | None = None, boldness: str | None = None) -> dict:
    """Scored candidates for one slot. `selected` = section ids already chosen for this plan (drives MMR and the source cap)."""
    w = weights or weights_for(boldness)
    selected = selected or []
    archetypes = [a.strip() for a in slot.split("|")]
    q = f"SELECT s.*, src.lists AS src_lists, src.template AS src_template, src.category AS src_category FROM section s " \
        f"JOIN source_site src ON src.id = s.source_site_id WHERE s.archetype IN ({','.join('?' * len(archetypes))})"
    args: list = list(archetypes)
    if category:
        q += " AND (src.category = ? OR src.category IS NULL)"
        args.append(category)
    rows = [dict(r) for r in lib.db.execute(q, args).fetchall()]

    recent = recent_projects(lib, project_id)
    used_recent = {r["section_id"] for r in lib.db.execute(
        f"SELECT section_id FROM usage WHERE project_id IN ({','.join('?' * len(recent))})", recent).fetchall()} if recent else set()
    src_recent = {r["source_site_id"] for r in lib.db.execute(
        f"SELECT DISTINCT s.source_site_id FROM usage u JOIN section s ON s.id = u.section_id WHERE u.project_id IN ({','.join('?' * len(recent))})",
        recent).fetchall()} if recent else set()
    uses = {}
    for r in lib.db.execute("SELECT section_id, used_at FROM usage WHERE project_id IS NOT ?", (project_id,)).fetchall():
        uses[r["section_id"]] = uses.get(r["section_id"], 0) + 0.5 ** (_days_since(r["used_at"]) / USAGE_HALF_LIFE_DAYS)
    sel_rows = {r["id"]: r["source_site_id"] for r in lib.db.execute(
        f"SELECT id, source_site_id FROM section WHERE id IN ({','.join('?' * len(selected))})", selected).fetchall()} if selected else {}
    src_count: dict[str, int] = {}
    for s in sel_rows.values():
        src_count[s] = src_count.get(s, 0) + 1
    total = max(plan_size, len(selected) + 1)

    ids = [r["id"] for r in rows] + selected
    vecs = {kind: lib.vectors(kind, ids) for kind in ("visual", "structure", "content")}
    expr = X.scores(lib, [r["id"] for r in rows])
    mood = [m.lower() for m in (mood or [])]
    avoid = [a.lower() for a in (avoid or [])]

    results, excluded = [], {"used_recently": 0, "source_cap": 0, "already_selected": 0}
    for r in rows:
        r["tags"] = json.loads(r["tags"]) if r.get("tags") else {}
        r["src_lists"] = json.loads(r["src_lists"]) if r.get("src_lists") else {}
        why = None
        if r["id"] in selected:
            why = "already_selected"
        elif r["id"] in used_recent:
            why = "used_recently"
        elif (src_count.get(r["source_site_id"], 0) + 1) / total > MAX_SOURCE_SHARE:
            why = "source_cap"
        if why:
            excluded[why] += 1
            if not include_excluded:
                continue

        fit = F.content_fit(content_shape, vecs["content"][r["id"]]) if content_shape and r["id"] in vecs["content"] else 0.5
        tags = _all_tags(r)
        style = (len(tags & set(mood)) / len(mood)) if mood else 0.5
        avoided = sorted(tags & set(avoid))
        if avoided:  # each avoided tag present costs half of the style score's share
            style = max(0.0, style - 0.5 * len(avoided) / len(avoid))
        quality, q_from = quality_of(r, {"lists": r["src_lists"]})
        use_pen = min(1.0, uses.get(r["id"], 0.0))
        src_pen = (0.5 if r["source_site_id"] in src_recent else 0.0) + 0.5 * src_count.get(r["source_site_id"], 0) / total
        mmr = max((section_similarity(vecs, r["id"], s) for s in selected), default=0.0)
        ex = expr.get(r["id"], 0.5)
        score = w.fit * fit + w.style * style + w.quality * quality + w.expressive * ex - w.use * use_pen - w.source * src_pen - w.mmr * mmr
        results.append({
            "section_id": r["id"], "archetype": r["archetype"], "score": round(score, 4),
            "components": {"fit": round(fit, 3), "style": round(style, 3), "avoided": avoided, "quality": round(quality, 3), "quality_from": q_from,
                           "expressive": round(ex, 3), "usage_penalty": round(use_pen, 3), "source_penalty": round(src_pen, 3), "similarity_to_selected": round(mmr, 3)},
            "excluded": why, "source": {"id": r["source_site_id"], "template": r["src_template"], "lists": r["src_lists"]},
            "name": r["name"], "heading": r["heading"], "tags": sorted(tags), "depth": r["capture_depth"],
            "screenshot": lib.abs(r["screenshot"]), "page_url": r["page_url"], "selector": r["selector"],
            "height": r["height"], "stale": _days_since(r["captured_at"]) > STALE_DAYS,
        })
    results.sort(key=lambda x: (x["excluded"] is not None, -x["score"]))
    eligible = sum(1 for x in results if not x["excluded"])
    return {"slot": slot, "candidates": results[:k], "eligible": eligible, "excluded": excluded,
            "gap": eligible < 6, "recent_projects": recent}


def coverage_report(lib: Library, category: str | None = None, project_id: str | None = None, min_candidates: int = 6) -> dict:
    recent = recent_projects(lib, project_id)
    used = {r["section_id"] for r in lib.db.execute(
        f"SELECT section_id FROM usage WHERE project_id IN ({','.join('?' * len(recent))})", recent).fetchall()} if recent else set()
    q = "SELECT s.id, s.archetype, s.capture_depth, s.captured_at, s.source_site_id FROM section s JOIN source_site src ON src.id = s.source_site_id"
    args = []
    if category:
        q += " WHERE (src.category = ? OR src.category IS NULL)"
        args.append(category)
    stats = {a: {"eligible": 0, "fresh": 0, "verified": 0, "sources": set()} for a in ARCHETYPES}
    for r in lib.db.execute(q, args).fetchall():
        a = stats.setdefault(r["archetype"], {"eligible": 0, "fresh": 0, "verified": 0, "sources": set()})
        if r["id"] in used:
            continue
        a["eligible"] += 1
        a["sources"].add(r["source_site_id"])
        a["fresh"] += _days_since(r["captured_at"]) <= STALE_DAYS
        a["verified"] += r["capture_depth"] == "verified"
    out = {a: {**v, "sources": len(v["sources"]), "gap": v["fresh"] < min_candidates or len(v["sources"]) < 3} for a, v in stats.items()}
    totals = lib.db.execute("SELECT COUNT(*) n, COUNT(DISTINCT source_site_id) s FROM section").fetchone()
    return {"category": category, "min_candidates": min_candidates, "archetypes": out,
            "gaps": [a for a, v in out.items() if v["gap"] and a != "unknown"],
            "totals": {"sections": totals["n"], "sources": totals["s"]}}
