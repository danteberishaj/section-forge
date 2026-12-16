"""Site fingerprints, the novelty check against past builds, plan rule checks, and usage recording.

A plan is {"pages": {"home": [{"section_id": "...", "slot": "hero", "operators": ["mirror"]}, ...]},
           "token_profile": {"type_ratio": 1.33, "spacing_base": 8, "radius": 12, "color_temp": -0.2,
                             "contrast": 12.5, "motion": "subtle", "dark": false}}   # token_profile optional
"""

from __future__ import annotations

import json

import numpy as np

from section_forge.library import features as F
from section_forge.library.db import Library, now
from section_forge.library.search import MAX_SOURCE_SHARE, recent_projects, section_similarity

TAU = 0.35
WEIGHTS = {"sequence": 0.30, "layout": 0.25, "sections": 0.20, "sources": 0.10, "tokens": 0.15}
MOTION_LEVEL = {"none": 0.0, "subtle": 0.5, "rich": 1.0}
TOKEN_SCALE = {"type_ratio": 0.5, "spacing_base": 8, "radius": 16, "color_temp": 1.0, "contrast": 7, "motion": 1.0, "dark": 1.0}


def _items(plan: dict) -> dict[str, list[dict]]:
    pages = plan.get("pages") or {}
    return {p: [{"section_id": x} if isinstance(x, str) else x for x in items] for p, items in pages.items()}


def fingerprint(lib: Library, plan: dict) -> dict:
    pages = _items(plan)
    ids = [it["section_id"] for items in pages.values() for it in items]
    rows = {r["id"]: dict(r) for r in lib.db.execute(
        f"SELECT id, archetype, source_site_id FROM section WHERE id IN ({','.join('?' * len(ids))})", ids).fetchall()} if ids else {}
    missing = [i for i in ids if i not in rows]
    if missing:
        raise KeyError(f"Unknown section ids: {missing}")
    seq = {p: [it.get("slot") or rows[it["section_id"]]["archetype"] for it in items] for p, items in pages.items()}
    vis = lib.vectors("visual", ids)
    layout = np.mean([vis[i] for i in ids if i in vis], axis=0).astype(np.float32) if any(i in vis for i in ids) else None
    ops = {it["section_id"]: sorted(it.get("operators") or []) for items in pages.values() for it in items}
    return {"archetype_sequence": seq, "section_ids": ids, "source_ids": sorted({rows[i]["source_site_id"] for i in ids}),
            "operators": ops, "token_profile": plan.get("token_profile"), "layout_vector": layout}


def _levenshtein(a: list[str], b: list[str]) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def _seq_distance(a: dict, b: dict) -> float:
    pages = set(a) | set(b)
    ds = []
    for p in pages:
        x, y = a.get(p, []), b.get(p, [])
        ds.append(_levenshtein(x, y) / max(1, len(x), len(y)) if x and y else 1.0)
    return float(np.mean(ds)) if ds else 1.0


def _token_distance(a: dict | None, b: dict | None) -> float | None:
    if not a or not b:
        return None
    ds = []
    for k, scale in TOKEN_SCALE.items():
        if k in a and k in b:
            x, y = a[k], b[k]
            if k == "motion":
                x, y = MOTION_LEVEL.get(x, 0.5), MOTION_LEVEL.get(y, 0.5)
            ds.append(min(1.0, abs(float(x) - float(y)) / scale))
    return float(np.mean(ds)) if ds else None


def distance(a: dict, b: dict) -> dict:
    parts = {"sequence": _seq_distance(a["archetype_sequence"], b["archetype_sequence"])}
    if a.get("layout_vector") is not None and b.get("layout_vector") is not None:
        parts["layout"] = 1 - F.visual_similarity(a["layout_vector"], b["layout_vector"])
    sa, sb = set(a["section_ids"]), set(b["section_ids"])
    shared = sa & sb
    same_ops = sum(1 for s in shared if (a.get("operators") or {}).get(s, []) == (b.get("operators") or {}).get(s, []))
    parts["sections"] = 1 - (same_ops + 0.5 * (len(shared) - same_ops)) / max(1, len(sa | sb))
    parts["sources"] = 1 - len(set(a["source_ids"]) & set(b["source_ids"])) / max(1, len(set(a["source_ids"]) | set(b["source_ids"])))
    t = _token_distance(a.get("token_profile"), b.get("token_profile"))
    if t is not None:
        parts["tokens"] = t
    wsum = sum(WEIGHTS[k] for k in parts)
    parts["combined"] = sum(WEIGHTS[k] * v for k, v in parts.items()) / wsum
    return {k: round(v, 4) for k, v in parts.items()}


def _stored(lib: Library, exclude: str | None, category: str | None) -> list[dict]:
    q = "SELECT f.*, p.category FROM site_fingerprint f JOIN project p ON p.id = f.project_id WHERE f.project_id IS NOT ?"
    args: list = [exclude]
    if category:
        q += " AND p.category = ?"
        args.append(category)
    out = []
    for r in lib.db.execute(q, args).fetchall():
        d = dict(r)
        for k in ("archetype_sequence", "section_ids", "source_ids", "operators", "token_profile"):
            d[k] = json.loads(d[k]) if d.get(k) else None
        d["layout_vector"] = np.frombuffer(d["layout_vector"], dtype=np.float32) if d.get("layout_vector") else None
        out.append(d)
    return out


def plan_rule_check(lib: Library, plan: dict, project_id: str | None = None) -> list[dict]:
    pages = _items(plan)
    ids = [it["section_id"] for items in pages.values() for it in items]
    src = {r["id"]: r["source_site_id"] for r in lib.db.execute(
        f"SELECT id, source_site_id FROM section WHERE id IN ({','.join('?' * len(ids))})", ids).fetchall()} if ids else {}
    problems = []
    for p, items in pages.items():
        n = len({src[it["section_id"]] for it in items})
        if len(items) >= 3 and n < 3:
            problems.append({"rule": "min_sources_per_page", "page": p, "sources": n, "need": 3})
    counts: dict[str, int] = {}
    for i in ids:
        counts[src[i]] = counts.get(src[i], 0) + 1
    for s, c in counts.items():
        if ids and c / len(ids) > MAX_SOURCE_SHARE:
            problems.append({"rule": "max_source_share", "source": s, "share": round(c / len(ids), 3), "max": MAX_SOURCE_SHARE})
    recent = recent_projects(lib, project_id)
    if recent and ids:
        rows = lib.db.execute(f"SELECT DISTINCT section_id, project_id FROM usage WHERE project_id IN ({','.join('?' * len(recent))}) "
                              f"AND section_id IN ({','.join('?' * len(ids))})", recent + ids).fetchall()
        for r in rows:
            problems.append({"rule": "used_in_recent_project", "section_id": r["section_id"], "project_id": r["project_id"]})
    if len(ids) != len(set(ids)):
        problems.append({"rule": "duplicate_section", "sections": sorted({i for i in ids if ids.count(i) > 1})})
    return problems


def check_novelty(lib: Library, project_id: str | None, plan: dict, tau: float = TAU, category: str | None = None) -> dict:
    fp = fingerprint(lib, plan)
    rules = plan_rule_check(lib, plan, project_id)
    past = _stored(lib, project_id, category)
    if not past:
        return {"novelty": 1.0, "ok": not rules, "tau": tau, "nearest": None, "compared": 0, "rule_problems": rules, "suggest_swap": None}
    dists = [(p["project_id"], distance(fp, p), p) for p in past]
    nearest_id, nearest, nearest_fp = min(dists, key=lambda x: x[1]["combined"])
    # The plan section most similar to anything in the nearest site is the best swap candidate.
    vecs = {k: lib.vectors(k, fp["section_ids"] + nearest_fp["section_ids"]) for k in ("visual", "structure")}
    swap = max(((s, max(section_similarity(vecs, s, t) for t in nearest_fp["section_ids"])) for s in fp["section_ids"]),
               key=lambda x: x[1], default=(None, 0))
    return {"novelty": nearest["combined"], "ok": nearest["combined"] >= tau and not rules, "tau": tau,
            "nearest": {"project_id": nearest_id, "distance": nearest}, "compared": len(past),
            "rule_problems": rules, "suggest_swap": {"section_id": swap[0], "similarity": round(swap[1], 3)} if swap[0] else None}


def record_usage(lib: Library, project_id: str, plan: dict, *, name: str | None = None, category: str | None = None,
                 brief_hash: str | None = None) -> dict:
    """Record what a finished build used (replaces an earlier record for the same project) and store its fingerprint."""
    fp = fingerprint(lib, plan)
    ts = now()
    lib.db.execute("""INSERT INTO project (id, name, category, brief_hash, created_at) VALUES (?,?,?,?,?)
                      ON CONFLICT(id) DO UPDATE SET name=COALESCE(excluded.name, name), category=COALESCE(excluded.category, category),
                      brief_hash=COALESCE(excluded.brief_hash, brief_hash)""", (project_id, name, category, brief_hash, ts))
    lib.db.execute("DELETE FROM usage WHERE project_id = ?", (project_id,))
    for page, items in _items(plan).items():
        for it in items:
            lib.db.execute("INSERT OR REPLACE INTO usage VALUES (?,?,?,?,?,?)",
                           (project_id, it["section_id"], page, it.get("slot") or "", json.dumps(it.get("operators") or []), ts))
    lib.db.execute("INSERT OR REPLACE INTO site_fingerprint VALUES (?,?,?,?,?,?,?,?)",
                   (project_id, json.dumps(fp["archetype_sequence"]), json.dumps(fp["section_ids"]), json.dumps(fp["source_ids"]),
                    json.dumps(fp["operators"]), json.dumps(fp["token_profile"]) if fp["token_profile"] else None,
                    fp["layout_vector"].tobytes() if fp["layout_vector"] is not None else None, ts))
    lib.db.commit()
    return {"project_id": project_id, "sections": len(fp["section_ids"]), "sources": len(fp["source_ids"])}
